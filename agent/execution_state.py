import json
import sqlite3
import os

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone


class ExecutionState:

    def __init__(self, db_path=None):

        self.db_path = Path(
            db_path or
            Path(__file__).resolve().parent
            / "state"
            / "execution.db"
        )

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700
        )

        self.initialize()

    def connect(self):

        conn = sqlite3.connect(self.db_path)

        conn.row_factory = sqlite3.Row

        return conn

    def now(self):

        return datetime.now(timezone.utc).isoformat()

    def initialize(self):

        fd = os.open(
            self.db_path,
            os.O_CREAT | os.O_RDWR,
            0o600
        )

        os.close(fd)

        os.chmod(self.db_path, 0o600)

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    CREATE TABLE IF NOT EXISTS execution_state (
                        action_id TEXT PRIMARY KEY,
                        plan_id TEXT NOT NULL,
                        asset_id TEXT NOT NULL,
                        action TEXT NOT NULL,
                        status TEXT NOT NULL CHECK(
                            status IN (
                                'CLAIMED',
                                'EXECUTING',
                                'RESULT_READY',
                                'REPORTED'
                            )
                        ),
                        result TEXT,
                        updated_at TEXT NOT NULL
                    )
                """)

                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_unfinished_execution
                    ON execution_state(asset_id)
                    WHERE status != 'REPORTED'
                """)

    def record_claim(self, action):

        with closing(self.connect()) as conn:

            with conn:

                conn.execute("""
                    INSERT INTO execution_state (
                        action_id,
                        plan_id,
                        asset_id,
                        action,
                        status,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    action["action_id"],
                    action["plan_id"],
                    action["asset_id"],
                    action["action"],
                    "CLAIMED",
                    self.now()
                ))

    def transition(
        self,
        action_id,
        expected,
        target,
        result=None
    ):

        allowed = {
            "CLAIMED": "EXECUTING",
            "EXECUTING": "RESULT_READY",
            "RESULT_READY": "REPORTED"
        }

        if allowed.get(expected) != target:
            raise ValueError("Invalid state transition")

        if target == "RESULT_READY":

            if not isinstance(result, dict):
                raise ValueError("Execution result required")

        elif result is not None:

            raise ValueError("Unexpected execution result")

        with closing(self.connect()) as conn:

            with conn:

                cursor = conn.execute("""
                    UPDATE execution_state
                    SET status = ?,
                        result = COALESCE(?, result),
                        updated_at = ?
                    WHERE action_id = ?
                    AND status = ?
                """, (
                    target,
                    json.dumps(result)
                    if result is not None
                    else None,
                    self.now(),
                    action_id,
                    expected
                ))

                if cursor.rowcount != 1:
                    raise ValueError(
                        "Execution transition rejected"
                    )

    def get_unfinished(self):

        with closing(self.connect()) as conn:

            rows = conn.execute("""
                SELECT *
                FROM execution_state
                WHERE status != 'REPORTED'
                ORDER BY updated_at ASC
            """).fetchall()

            records = []

            for row in rows:

                record = dict(row)

                if record["result"] is not None:

                    record["result"] = json.loads(
                        record["result"]
                    )

                records.append(record)

            return records