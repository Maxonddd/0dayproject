import json
import sqlite3
from uuid import uuid4
from datetime import datetime, timezone

from contextlib import closing

from backend.database.db_manager import DatabaseManager
from backend.response.action_queue import ActionQueue


class ResponsePlanStore:

    def __init__(self, db=None):

        self.db = db or DatabaseManager()

        self.initialize()
        self.queue = ActionQueue(self.db)
        self.initialize_plan_guard()

    def connect(self):

        conn = self.db.connect()

        conn.row_factory = sqlite3.Row

        return conn

    def initialize(self):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    CREATE TABLE IF NOT EXISTS response_plans (
                        plan_id TEXT PRIMARY KEY,
                        incident_id TEXT NOT NULL,
                        asset_id TEXT NOT NULL,

                        source TEXT NOT NULL
                            CHECK(source IN (
                                'REAL',
                                'SIMULATION'
                            )),

                        status TEXT NOT NULL
                            CHECK(status IN (
                                'AWAITING_APPROVAL',
                                'APPROVED',
                                'RUNNING',
                                'BLOCKED',
                                'AWAITING_CLOSURE',
                                'CLOSED',
                                'FAILED',
                                'CANCELLED'
                            )),

                        approved_by TEXT,
                        approved_at TEXT,
                        closed_by TEXT,
                        closed_at TEXT,

                        created_at TEXT NOT NULL,
                        payload TEXT NOT NULL
                    )
                """)

                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_active_response_plan
                    ON response_plans(asset_id)
                    WHERE status IN (
                        'AWAITING_APPROVAL',
                        'APPROVED',
                        'RUNNING',
                        'BLOCKED',
                        'AWAITING_CLOSURE'
                    )
                """)

    def serialize(self, row):

        if row is None:
            return None

        result = dict(row)

        payload = json.loads(
            result.pop("payload")
        )

        payload.update(result)

        return payload

    def validate_execution_scope(self, plan):

        if plan["source"] not in self.queue.ALLOWED_SOURCES:
            raise ValueError("Unauthorized execution source")

        if plan["asset_id"] not in self.queue.LAB_ASSETS:
            raise ValueError("Unauthorized asset")

    def save_plan(self, plan):

        if plan["status"] != "AWAITING_APPROVAL":
            raise ValueError("Invalid initial plan status")

        if plan["approved_by"] is not None:
            raise ValueError("Plan must not be pre-approved")

        self.validate_execution_scope(plan)

        try:

            with closing(self.connect()) as conn:

                with conn:

                    conn.execute("""
                        INSERT INTO response_plans (
                            plan_id,
                            incident_id,
                            asset_id,
                            source,
                            status,
                            created_at,
                            payload
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        plan["plan_id"],
                        plan["incident_id"],
                        plan["asset_id"],
                        plan["source"],
                        plan["status"],
                        plan["created_at"],
                        json.dumps(plan)
                    ))

        except sqlite3.IntegrityError as error:

            raise ValueError(
                "Asset already has an active plan "
                "or plan data is invalid"
            ) from error

        return self.get_plan(plan["plan_id"])

    def get_plan(self, plan_id):

        with closing(self.connect()) as conn:

            row = conn.execute("""
                SELECT *
                FROM response_plans
                WHERE plan_id = ?
            """, (plan_id,)).fetchone()

            return self.serialize(row)

    def get_plans(self):

        with closing(self.connect()) as conn:

            rows = conn.execute("""
                SELECT *
                FROM response_plans
                ORDER BY created_at DESC
            """).fetchall()

            return [
                self.serialize(row)
                for row in rows
            ]

    def approve_plan(self, plan_id, analyst_id):

        if not analyst_id:
            raise ValueError("Analyst ID required")

        user = self.db.get_user(analyst_id)

        if user is None or user["role"] not in {"SOC_ANALYST", "SYSTEM_ADMIN"}:
            raise ValueError("Analyst privileges required")

        approved_at = datetime.now(
            timezone.utc
        ).isoformat()

        with closing(self.connect()) as conn:

            with conn:

                cursor = conn.execute("""
                    UPDATE response_plans
                    SET status = 'APPROVED',
                        approved_by = ?,
                        approved_at = ?
                    WHERE plan_id = ?
                    AND status = 'AWAITING_APPROVAL'
                    AND source IN ('SIMULATION', 'REAL')
                    AND asset_id IN (?, ?, ?, ?)
                """, (
                    analyst_id,
                    approved_at,
                    plan_id,
                    *sorted(self.queue.LAB_ASSETS)
                ))

                if cursor.rowcount != 1:
                    raise ValueError(
                        "Plan cannot be approved"
                    )

        return self.get_plan(plan_id)

    def start_plan(self, plan_id):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                row = conn.execute("""
                    SELECT *
                    FROM response_plans
                    WHERE plan_id = ?
                    AND status = 'APPROVED'
                    AND approved_by IS NOT NULL
                    AND approved_at IS NOT NULL
                """, (plan_id,)).fetchone()

                if row is None:

                    raise ValueError(
                        "Plan is not approved"
                    )

                plan = self.serialize(row)

                self.validate_execution_scope(plan)

                steps = plan["steps"]

                if not steps:

                    raise ValueError("Plan has no steps")

                first_step = steps[0]

                if (
                    first_step["step"] != 1
                    or first_step["status"] != "WAITING"
                    or first_step["action"]
                    != "ACTIVATE_BACKUP_AND_ISOLATE"
                ):

                    raise ValueError(
                        "Invalid initial response step"
                    )

                active_action = conn.execute("""
                    SELECT action_id
                    FROM action_queue
                    WHERE asset_id = ?
                    AND status IN (
                        'AWAITING_APPROVAL',
                        'PENDING',
                        'RUNNING'
                    )
                """, (
                    plan["asset_id"],
                )).fetchone()

                if active_action is not None:

                    raise ValueError(
                        "Asset already has an active action"
                    )

                action_id = str(uuid4())

                created_at = datetime.now(
                    timezone.utc
                ).isoformat()

                conn.execute("""
                    INSERT INTO action_queue (
                        action_id,
                        incident_id,
                        source,
                        asset_id,
                        action,
                        approved_by,
                        approved_at,
                        status,
                        created_at,
                        plan_id,
                        step_number
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    action_id,
                    plan["incident_id"],
                    plan["source"],
                    plan["asset_id"],
                    first_step["action"],
                    plan["approved_by"],
                    plan["approved_at"],
                    "PENDING",
                    created_at,
                    plan_id,
                    1
                ))

                first_step["status"] = "QUEUED"
                first_step["action_id"] = action_id

                plan["status"] = "RUNNING"

                cursor = conn.execute("""
                    UPDATE response_plans
                    SET status = 'RUNNING',
                        payload = ?
                    WHERE plan_id = ?
                    AND status = 'APPROVED'
                """, (
                    json.dumps(plan),
                    plan_id
                ))

                if cursor.rowcount != 1:

                    raise ValueError(
                        "Unable to start plan"
                    )

        return self.get_plan(plan_id)


    def close_plan(self, plan_id, analyst_id):

        user = self.db.get_user(analyst_id)

        if user is None or user["role"] not in {"SOC_ANALYST", "SYSTEM_ADMIN"}:
            raise ValueError("Analyst privileges required")

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                row = conn.execute("""
                    SELECT *
                    FROM response_plans
                    WHERE plan_id = ?
                    AND status = 'AWAITING_CLOSURE'
                """, (plan_id,)).fetchone()

                if row is None:
                    raise ValueError(
                        "Plan is not ready for closure"
                    )

                plan = self.serialize(row)

                self.validate_execution_scope(plan)

                if not plan["approved_by"] or not plan["approved_at"]:
                    raise ValueError("Missing initial approval")

                expected_actions = [
                    "ACTIVATE_BACKUP_AND_ISOLATE",
                    "VERIFY_STATUS",
                    "VERIFY_THREAT_REMOVAL",
                    "RECOVER_ASSET",
                    "VERIFY_STATUS"
                ]

                steps = plan["steps"]

                if len(steps) != 5:
                    raise ValueError("Invalid response sequence")

                records = conn.execute("""
                    SELECT *
                    FROM action_queue
                    WHERE plan_id = ?
                    ORDER BY step_number
                """, (plan_id,)).fetchall()

                if len(records) != 5:
                    raise ValueError("Missing execution evidence")

                for number, record in enumerate(
                    records, start=1
                ):

                    action = self.queue.serialize(record)

                    step = steps[number - 1]

                    if (
                        action["step_number"] != number
                        or step["step"] != number
                        or action["action"] != expected_actions[number - 1]
                        or step["action"] != action["action"]
                        or step["action_id"] != action["action_id"]
                        or action["status"] != "VERIFIED"
                        or step["status"] != "VERIFIED"
                        or not action["completed_at"]
                    ):
                        raise ValueError(
                            "Invalid execution sequence"
                        )

                    for key in (
                        "asset_id",
                        "incident_id",
                        "source",
                        "approved_by",
                        "approved_at"
                    ):

                        if action[key] != plan[key]:
                            raise ValueError(
                                "Execution evidence mismatch"
                            )

                    result = action["result"]

                    if step.get("result") != result:
                        raise ValueError(
                            "Plan evidence mismatch"
                        )

                    if not self.queue.validate_result(
                        action, result
                    ):
                        raise ValueError(
                            "Execution verification failed"
                        )

                    status = result["service_status"]

                    if number <= 3:

                        if (
                            status.get("primary_healthy") is not False
                            or status.get("backup_healthy") is not True
                        ):
                            raise ValueError(
                                "Containment evidence invalid"
                            )

                    else:

                        if (
                            status.get("primary_healthy") is not True
                            or status.get("backup_healthy") is not False
                        ):
                            raise ValueError(
                                "Recovery evidence invalid"
                            )

                active = conn.execute("""
                    SELECT action_id
                    FROM action_queue
                    WHERE asset_id = ?
                    AND status IN (
                        'AWAITING_APPROVAL',
                        'PENDING',
                        'RUNNING'
                    )
                """, (plan["asset_id"],)).fetchone()

                if active is not None:
                    raise ValueError(
                        "Asset still has an active action"
                    )

                closed_at = datetime.now(
                    timezone.utc
                ).isoformat()

                plan["status"] = "CLOSED"
                plan["closed_by"] = analyst_id
                plan["closed_at"] = closed_at

                plan["closure_summary"] = {
                    "verified_steps": 5,
                    "verification_scope": "LAB",
                    "last_verified_service_status": (
                        records and result["service_status"]
                    ),
                    "soc_approved": True
                }

                cursor = conn.execute("""
                    UPDATE response_plans
                    SET status = 'CLOSED',
                        closed_by = ?,
                        closed_at = ?,
                        payload = ?
                    WHERE plan_id = ?
                    AND status = 'AWAITING_CLOSURE'
                """, (
                    analyst_id,
                    closed_at,
                    json.dumps(plan),
                    plan_id
                ))

                if cursor.rowcount != 1:
                    raise ValueError("Plan closure failed")

        return self.get_plan(plan_id)

    def initialize_plan_guard(self):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    CREATE TRIGGER IF NOT EXISTS
                    prevent_standalone_action

                    BEFORE INSERT ON action_queue

                    WHEN NEW.plan_id IS NULL

                    AND EXISTS (
                        SELECT 1
                        FROM response_plans
                        WHERE asset_id = NEW.asset_id
                        AND status IN (
                            'AWAITING_APPROVAL',
                            'APPROVED',
                            'RUNNING',
                            'BLOCKED',
                            'AWAITING_CLOSURE'
                        )
                    )

                    BEGIN

                        SELECT RAISE(
                            ABORT,
                            'Asset locked by response plan'
                        );

                    END
                """)

                conn.execute("""
                    CREATE TRIGGER IF NOT EXISTS
                    prevent_plan_with_active_action

                    BEFORE INSERT ON response_plans

                    WHEN EXISTS (
                        SELECT 1
                        FROM action_queue
                        WHERE asset_id = NEW.asset_id
                        AND status IN (
                            'AWAITING_APPROVAL',
                            'PENDING',
                            'RUNNING'
                        )
                    )

                    BEGIN

                        SELECT RAISE(
                            ABORT,
                            'Asset already has an active action'
                        );

                    END
                """)
