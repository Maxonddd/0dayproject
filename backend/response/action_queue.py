import json
import sqlite3
import secrets
import hashlib

from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4

from backend.database.db_manager import DatabaseManager


class ActionQueue:

    ALLOWED_SOURCES = {"SIMULATION", "REAL"}

    ALLOWED_ACTIONS = {
        "ACTIVATE_BACKUP_AND_ISOLATE",
        "RECOVER_ASSET",
        "VERIFY_THREAT_REMOVAL",
        "VERIFY_STATUS"
    }

    LAB_ASSETS = {
        "IT-001",
        "CAM-001",
        "CAM-002",
        "IOT-002"
    }

    DATABASE_ASSETS = {
        "CAM-001",
        "CAM-002",
        "IOT-002"
    }

    def __init__(self, db=None):

        self.db = db or DatabaseManager()

        self.initialize()
        self.migrate_plan_columns()
        self.migrate_executor_columns()
        self.migrate_action_types()

    def now(self):

        return datetime.now(timezone.utc).isoformat()

    def connect(self):

        conn = self.db.connect()

        conn.row_factory = sqlite3.Row

        return conn

    def initialize(self):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    CREATE TABLE IF NOT EXISTS action_queue (
                        action_id TEXT PRIMARY KEY,
                        incident_id TEXT NOT NULL,
                        source TEXT NOT NULL
                            CHECK(source IN (
                                'REAL',
                                'SIMULATION'
                            )),
                        asset_id TEXT NOT NULL,
                        action TEXT NOT NULL
                            CHECK(action IN (
                                'ACTIVATE_BACKUP_AND_ISOLATE',
                                'RECOVER_ASSET',
                                'VERIFY_STATUS'
                            )),
                        approved_by TEXT,
                        status TEXT NOT NULL
                            CHECK(status IN (
                                'AWAITING_APPROVAL',
                                'PENDING',
                                'RUNNING',
                                'VERIFIED',
                                'FAILED',
                                'CANCELLED'
                            )),
                        result TEXT,
                        created_at TEXT NOT NULL,
                        approved_at TEXT,
                        started_at TEXT,
                        completed_at TEXT
                    )
                """)

                conn.execute("""
                    CREATE INDEX IF NOT EXISTS
                    idx_action_queue_status
                    ON action_queue(status, created_at)
                """)

                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_active_asset_action
                    ON action_queue(asset_id)
                    WHERE status IN (
                        'AWAITING_APPROVAL',
                        'PENDING',
                        'RUNNING'
                    )
                """)


    def migrate_plan_columns(self):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                columns = {
                    row["name"]
                    for row in conn.execute(
                        "PRAGMA table_info(action_queue)"
                    )
                }

                if "plan_id" not in columns:

                    conn.execute("""
                        ALTER TABLE action_queue
                        ADD COLUMN plan_id TEXT
                    """)

                if "step_number" not in columns:

                    conn.execute("""
                        ALTER TABLE action_queue
                        ADD COLUMN step_number INTEGER
                    """)

                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_unique_plan_step
                    ON action_queue(plan_id, step_number)
                    WHERE plan_id IS NOT NULL
                """)


    def migrate_executor_columns(self):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                columns = {
                    row["name"]
                    for row in conn.execute(
                        "PRAGMA table_info(action_queue)"
                    )
                }

                if "executor_id" not in columns:

                    conn.execute("""
                        ALTER TABLE action_queue
                        ADD COLUMN executor_id TEXT
                    """)

                if "claim_token_hash" not in columns:

                    conn.execute("""
                        ALTER TABLE action_queue
                        ADD COLUMN claim_token_hash TEXT
                    """)

                if "claimed_at" not in columns:

                    conn.execute("""
                        ALTER TABLE action_queue
                        ADD COLUMN claimed_at TEXT
                    """)

    def migrate_action_types(self):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                schema = conn.execute("""
                    SELECT sql FROM sqlite_master
                    WHERE type = 'table'
                    AND name = 'action_queue'
                """).fetchone()["sql"]

                if "'VERIFY_THREAT_REMOVAL'" in schema:
                    return

                objects = conn.execute("""
                    SELECT sql FROM sqlite_master
                    WHERE tbl_name = 'action_queue'
                    AND type IN ('index', 'trigger')
                    AND sql IS NOT NULL
                """).fetchall()

                columns = [
                    row["name"]
                    for row in conn.execute(
                        "PRAGMA table_info(action_queue)"
                    )
                ]

                assert schema.count("'VERIFY_STATUS'") == 1

                new_schema = schema.replace(
                    "'VERIFY_STATUS'",
                    "'VERIFY_STATUS', 'VERIFY_THREAT_REMOVAL'"
                )

                new_schema = new_schema.replace(
                    "action_queue",
                    "action_queue_new",
                    1
                )

                conn.execute(new_schema)

                names = ", ".join(
                    '"' + name + '"'
                    for name in columns
                )

                conn.execute(
                    f"INSERT INTO action_queue_new ({names}) "
                    f"SELECT {names} FROM action_queue"
                )

                external_triggers = conn.execute("""
                    SELECT name, sql FROM sqlite_master
                    WHERE type = 'trigger'
                    AND tbl_name != 'action_queue'
                    AND sql LIKE '%action_queue%'
                """).fetchall()

                for trigger in external_triggers:

                    name = trigger["name"].replace('"', '""')

                    conn.execute(
                        f'DROP TRIGGER "{name}"'
                    )

                conn.execute("DROP TABLE action_queue")

                conn.execute("""
                    ALTER TABLE action_queue_new
                    RENAME TO action_queue
                """)

                for obj in objects:
                    conn.execute(obj["sql"])

                for trigger in external_triggers:
                    conn.execute(trigger["sql"])

    def serialize(self, row):

        if row is None:
            return None

        result = dict(row)
        result.pop("claim_token_hash", None)

        if result["result"] is not None:

            result["result"] = json.loads(
                result["result"]
            )

        return result

    def create_action(
        self,
        incident_id,
        source,
        asset_id,
        action
    ):

        if not incident_id:
            raise ValueError("Incident ID required")

        if source not in self.ALLOWED_SOURCES:
            raise ValueError("Invalid event source")

        if action not in self.ALLOWED_ACTIONS:
            raise ValueError("Unsupported action")

        if asset_id not in self.LAB_ASSETS:
            raise ValueError(
                "Asset is not authorized for execution"
            )

        action_id = str(uuid4())

        try:

            with closing(self.connect()) as conn:

                with conn:

                    conn.execute("""
                        INSERT INTO action_queue (
                            action_id,
                            incident_id,
                            source,
                            asset_id,
                            action,
                            status,
                            created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        action_id,
                        incident_id,
                        source,
                        asset_id,
                        action,
                        "AWAITING_APPROVAL",
                        self.now()
                    ))

        except sqlite3.IntegrityError as error:

            raise ValueError(
                "Unable to create action: "
                "asset may already have an active action"
            ) from error

        return self.get_action(action_id)

    def get_action(self, action_id):

        with closing(self.connect()) as conn:

            row = conn.execute("""
                SELECT *
                FROM action_queue
                WHERE action_id = ?
            """, (action_id,)).fetchone()

            return self.serialize(row)

    def get_actions(self):

        with closing(self.connect()) as conn:

            rows = conn.execute("""
                SELECT *
                FROM action_queue
                ORDER BY created_at DESC
            """).fetchall()

            return [
                self.serialize(row)
                for row in rows
            ]
        
    def approve_action(self, action_id, analyst_id):

        if not analyst_id:
            raise ValueError("Analyst ID required")

        user = self.db.get_user(analyst_id)

        if user is None or user["role"] not in {"SOC_ANALYST", "SYSTEM_ADMIN"}:
            raise ValueError("Analyst privileges required")

        with closing(self.connect()) as conn:

            with conn:

                cursor = conn.execute("""
                    UPDATE action_queue
                    SET status = 'PENDING',
                        approved_by = ?,
                        approved_at = ?
                    WHERE action_id = ?
                    AND status = 'AWAITING_APPROVAL'
                    AND plan_id IS NULL
                """, (
                    analyst_id,
                    self.now(),
                    action_id
                ))

                if cursor.rowcount != 1:
                    raise ValueError(
                        "Action cannot be approved"
                    )

        return self.get_action(action_id)

    def cancel_action(self, action_id, analyst_id):

        user = self.db.get_user(analyst_id)

        if user is None or user["role"] not in {"SOC_ANALYST", "SYSTEM_ADMIN"}:
            raise ValueError("Analyst privileges required")

        with closing(self.connect()) as conn:

            with conn:

                cursor = conn.execute("""
                    UPDATE action_queue
                    SET status = 'CANCELLED',
                        completed_at = ?,
                        result = ?
                    WHERE action_id = ?
                    AND status IN (
                        'AWAITING_APPROVAL',
                        'PENDING'
                    )
                    AND plan_id IS NULL
                """, (
                    self.now(),
                    json.dumps({
                        "cancelled_by": analyst_id
                    }),
                    action_id
                ))

                if cursor.rowcount != 1:
                    raise ValueError(
                        "Action cannot be cancelled"
                    )

        return self.get_action(action_id)



    def claim_action(self, executor_id):

        if executor_id != "sentinel-executor-01":
            raise ValueError("Unauthorized executor")

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                row = conn.execute("""
                    SELECT *
                    FROM action_queue
                    WHERE status = 'PENDING'
                    AND approved_by IS NOT NULL
                    AND approved_at IS NOT NULL
                    AND plan_id IS NOT NULL
                    ORDER BY created_at ASC
                    LIMIT 1
                """).fetchone()

                if row is None:
                    return None

                action = self.serialize(row)

                if action["source"] not in self.ALLOWED_SOURCES:
                    raise ValueError("Unauthorized execution source")

                if action["asset_id"] not in self.LAB_ASSETS:
                    raise ValueError("Unauthorized execution target")

                if action["action"] not in self.ALLOWED_ACTIONS:
                    raise ValueError("Unsupported action")

                self.load_action_plan(conn, action)

                claim_token = secrets.token_hex(32)

                token_hash = hashlib.sha256(
                    claim_token.encode("utf-8")
                ).hexdigest()

                claimed_at = self.now()

                cursor = conn.execute("""
                    UPDATE action_queue
                    SET status = 'RUNNING',
                        started_at = ?,
                        executor_id = ?,
                        claim_token_hash = ?,
                        claimed_at = ?
                    WHERE action_id = ?
                    AND status = 'PENDING'
                """, (
                    claimed_at,
                    executor_id,
                    token_hash,
                    claimed_at,
                    action["action_id"]
                ))

                if cursor.rowcount != 1:
                    raise ValueError("Action claim failed")

        claimed = self.get_action(action["action_id"])

        claimed["claim_token"] = claim_token

        return claimed

    def validate_result(self, action, result):

        if action.get("source") not in self.ALLOWED_SOURCES:
            return False

        if action.get("asset_id") not in self.LAB_ASSETS:
            return False

        if not isinstance(result, dict):
            return False

        if result.get("success") is not True:
            return False

        if result.get("asset_id") != action["asset_id"]:
            return False

        if result.get("action") != action["action"]:
            return False

        checks = result.get("checks", {})
        status = result.get("service_status", {})

        if not isinstance(checks, dict):
            return False

        if not isinstance(status, dict):
            return False

        if status.get("asset_id") != action["asset_id"]:
            return False

        if action["asset_id"] in self.DATABASE_ASSETS:

            required_checks = {
                "ACTIVATE_BACKUP_AND_ISOLATE": (
                    "sync_paused",
                    "backup_database_verified"
                ),
                "VERIFY_THREAT_REMOVAL": (
                    "sync_paused",
                    "backup_database_verified"
                ),
                "RECOVER_ASSET": (
                    "database_restored",
                    "database_verified",
                    "sync_resumed"
                )
            }

            required = required_checks.get(
                action["action"], ()
            )

            if not all(
                checks.get(key) is True
                for key in required
            ):
                return False

        if action["action"] == "ACTIVATE_BACKUP_AND_ISOLATE":

            return (
                checks.get("backup_activated") is True
                and checks.get("backup_verified") is True
                and checks.get("primary_isolated") is True
                and status.get("primary_healthy") is False
                and status.get("backup_healthy") is True
            )

        if action["action"] == "VERIFY_THREAT_REMOVAL":

            return (
                action["source"] == "SIMULATION"
                and result.get("verification_scope") == "LAB"
                and checks.get("primary_offline") is True
                and checks.get("backup_healthy") is True
                and checks.get("integrity_verified") is True
                and checks.get("scenario_finished") is True
                and status.get("primary_healthy") is False
                and status.get("backup_healthy") is True
            )

        if action["action"] == "RECOVER_ASSET":

            if action["source"] != "SIMULATION":
                return False

            return (
                checks.get("primary_started") is True
                and checks.get("health_check_passed") is True
                and checks.get("backup_deactivated") is True
                and status.get("primary_healthy") is True
                and status.get("backup_healthy") is False
            )

        if action["action"] == "VERIFY_STATUS":

            step = action.get("step_number")

            expected_states = {
                2: (False, True),
                5: (True, False)
            }

            expected = expected_states.get(step)

            if expected is None:
                return False

            if status.get("primary_healthy") is not expected[0]:
                return False

            if status.get("backup_healthy") is not expected[1]:
                return False

            return (
                checks == status
                and isinstance(
                    status.get("primary_healthy"), bool
                )
                and isinstance(
                    status.get("backup_healthy"), bool
                )
            )

        return False

    def load_action_plan(self, conn, action):

        row = conn.execute("""
            SELECT *
            FROM response_plans
            WHERE plan_id = ?
            AND status = 'RUNNING'
        """, (action["plan_id"],)).fetchone()

        if row is None:
            raise ValueError("No running response plan")

        plan = json.loads(row["payload"])

        plan.update({
            key: row[key]
            for key in row.keys()
            if key != "payload"
        })

        for key in (
            "asset_id",
            "incident_id",
            "source",
            "approved_by",
            "approved_at"
        ):
            if action[key] != plan[key]:
                raise ValueError("Action-plan mismatch")

        if not plan["approved_by"] or not plan["approved_at"]:
            raise ValueError("Plan approval missing")

        expected_actions = [
            "ACTIVATE_BACKUP_AND_ISOLATE",
            "VERIFY_STATUS",
            "VERIFY_THREAT_REMOVAL",
            "RECOVER_ASSET",
            "VERIFY_STATUS"
        ]

        steps = plan["steps"]

        if [step["action"] for step in steps] != expected_actions:
            raise ValueError("Invalid response sequence")

        if [step["step"] for step in steps] != [1, 2, 3, 4, 5]:
            raise ValueError("Invalid step numbering")

        number = action["step_number"]

        if number not in (1, 2, 3, 4, 5):
            raise ValueError("Step execution not enabled")

        if action["source"] == "REAL" and number > 2:
            raise ValueError(
                "Real recovery requires independent verification"
            )

        step = steps[number - 1]

        if (
            step["action_id"] != action["action_id"]
            or step["action"] != action["action"]
            or step["status"] != "QUEUED"
        ):
            raise ValueError("Invalid current step")

        for previous in steps[:number - 1]:

            if previous["status"] != "VERIFIED":
                raise ValueError("Previous step not verified")

            verified_action = conn.execute("""
                SELECT action_id
                FROM action_queue
                WHERE plan_id = ?
                AND step_number = ?
                AND action_id = ?
                AND status = 'VERIFIED'
            """, (
                plan["plan_id"],
                previous["step"],
                previous["action_id"]
            )).fetchone()

            if verified_action is None:
                raise ValueError("Previous evidence missing")

        if any(
            item["status"] != "WAITING"
            for item in steps[number:]
        ):
            raise ValueError("Invalid future step status")

        return plan

    def advance_plan(self, conn, plan, action, verified, result):

        number = action["step_number"]

        step = plan["steps"][number - 1]

        step["status"] = (
            "VERIFIED" if verified else "FAILED"
        )

        step["result"] = result
        step["completed_at"] = self.now()

        if not verified:

            plan["status"] = "BLOCKED"
            plan["blocked_reason"] = "Action verification failed"

        elif plan["source"] == "REAL" and number == 2:

            plan["status"] = "BLOCKED"
            plan["blocked_reason"] = (
                "Containment verified. Backup remains active. "
                "Real threat remediation and independent "
                "verification required before recovery."
            )

        elif number in (1, 2, 3, 4):

            next_step = plan["steps"][number]

            next_action_id = str(uuid4())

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
                next_action_id,
                plan["incident_id"],
                plan["source"],
                plan["asset_id"],
                next_step["action"],
                plan["approved_by"],
                plan["approved_at"],
                "PENDING",
                self.now(),
                plan["plan_id"],
                number + 1
            ))

            next_step["status"] = "QUEUED"
            next_step["action_id"] = next_action_id

        elif number == 5:

            plan["status"] = "AWAITING_CLOSURE"

            plan.pop("blocked_reason", None)

        cursor = conn.execute("""
            UPDATE response_plans
            SET status = ?,
                payload = ?
            WHERE plan_id = ?
            AND status = 'RUNNING'
        """, (
            plan["status"],
            json.dumps(plan),
            plan["plan_id"]
        ))

        if cursor.rowcount != 1:
            raise ValueError("Plan update failed")


    def validate_action_owner(
        self,
        row,
        executor_id,
        claim_token
    ):

        if executor_id != "sentinel-executor-01":
            raise ValueError("Unauthorized executor")

        if row["executor_id"] != executor_id:
            raise ValueError("Executor ownership mismatch")

        if not isinstance(claim_token, str):
            raise ValueError("Claim token required")

        if len(claim_token) != 64:
            raise ValueError("Invalid claim token")

        stored_hash = row["claim_token_hash"]

        if not stored_hash:
            raise ValueError("Action has no active claim")

        received_hash = hashlib.sha256(
            claim_token.encode("utf-8")
        ).hexdigest()

        if not secrets.compare_digest(
            stored_hash,
            received_hash
        ):
            raise ValueError("Invalid claim token")

    def complete_action(
        self,
        action_id,
        result,
        executor_id,
        claim_token
    ):


        with closing(self.connect()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                row = conn.execute("""
                    SELECT *
                    FROM action_queue
                    WHERE action_id = ?
                    AND status = 'RUNNING'
                """, (action_id,)).fetchone()

                if row is None:
                    raise ValueError("Action is not running")

                self.validate_action_owner(
                    row,
                    executor_id,
                    claim_token
                )

                action = self.serialize(row)

                plan = None

                if action["plan_id"] is not None:

                    plan = self.load_action_plan(
                        conn,
                        action
                    )

                verified = self.validate_result(
                    action,
                    result
                )

                if (
                    verified
                    and plan is not None
                    and action["step_number"] == 2
                ):

                    service = result["service_status"]

                    verified = (
                        service.get("primary_healthy") is False
                        and service.get("backup_healthy") is True
                    )

                if (
                    verified
                    and plan is not None
                    and action["step_number"] == 5
                ):

                    service = result["service_status"]

                    verified = (
                        service.get("primary_healthy") is True
                        and service.get("backup_healthy") is False
                    )

                status = (
                    "VERIFIED" if verified else "FAILED"
                )

                cursor = conn.execute("""
                    UPDATE action_queue
                    SET status = ?,
                        result = ?,
                        completed_at = ?,
                        claim_token_hash = NULL
                    WHERE action_id = ?
                    AND status = 'RUNNING'
                """, (
                    status,
                    json.dumps(result),
                    self.now(),
                    action_id
                ))

                if cursor.rowcount != 1:
                    raise ValueError("Action update failed")

                if plan is not None:

                    self.advance_plan(
                        conn,
                        plan,
                        action,
                        verified,
                        result
                    )

        return self.get_action(action_id)
