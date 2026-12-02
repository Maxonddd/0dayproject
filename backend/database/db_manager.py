
import os
import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from backend.models.security_event import SecurityEvent


class DatabaseManager:

    def __init__(self):

        default_path = Path(__file__).parent / "sentinel.db"

        self.db_path = Path(
            os.getenv(
                "SENTINEL_DB_PATH",
                str(default_path)
            )
        )

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )


    def connect(self):

        return sqlite3.connect(self.db_path)


    def initialize(self):

        conn = self.connect()
        cursor = conn.cursor()

        # Security Events
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                ip_address TEXT NOT NULL,
                event_type TEXT NOT NULL,
                details TEXT,
                timestamp TEXT NOT NULL
            )
        """)


        # Restricted Users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS restricted_users (
                user_id TEXT PRIMARY KEY,
                restricted_at TEXT NOT NULL
            )
        """)


        # Audit Logs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                action TEXT NOT NULL,
                source TEXT NOT NULL,
                reason TEXT,
                timestamp TEXT NOT NULL
            )
        """)


        # User Accounts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('ANALYST', 'OPERATOR', 'FIELD_TECH', 'MANAGER', 'EMPLOYEE', 'SYSTEM_ADMIN', 'ASSET_OPERATOR', 'ASSET_OWNER')),
                created_at TEXT NOT NULL
            )
        """)


        # Migration: databases created before the newer roles (OPERATOR /
        # FIELD_TECH / MANAGER, then SYSTEM_ADMIN / ASSET_OPERATOR /
        # ASSET_OWNER) have a CHECK that allows fewer roles. SQLite cannot
        # change a CHECK, so rebuild the table keeping every user.
        # A database made by the first version of PR #14 used SOC_ANALYST
        # for the SOC role; it is mapped to ANALYST.
        cursor.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'"
        )
        users_sql = (cursor.fetchone() or [""])[0] or ""

        if "ASSET_OWNER" not in users_sql or "'ANALYST'" not in users_sql:

            # Keep foreign keys in other tables pointing at "users".
            cursor.execute("PRAGMA legacy_alter_table = ON")
            cursor.execute("ALTER TABLE users RENAME TO users_old")
            cursor.execute("""
                CREATE TABLE users (
                    user_id TEXT PRIMARY KEY NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL
                        CHECK(role IN ('ANALYST', 'OPERATOR', 'FIELD_TECH', 'MANAGER', 'EMPLOYEE', 'SYSTEM_ADMIN', 'ASSET_OPERATOR', 'ASSET_OWNER')),
                    created_at TEXT NOT NULL
                )
            """)
            cursor.execute(
                "INSERT INTO users SELECT user_id, password_hash, "
                "CASE role WHEN 'SOC_ANALYST' THEN 'ANALYST' ELSE role END, "
                "created_at FROM users_old"
            )
            cursor.execute("DROP TABLE users_old")
            cursor.execute("PRAGMA legacy_alter_table = OFF")


        # Asset Assignments
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS asset_ownership (
                user_id TEXT NOT NULL,
                asset_id TEXT NOT NULL,
                assigned_by TEXT NOT NULL,
                assigned_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, asset_id),
                FOREIGN KEY (user_id)
                    REFERENCES users(user_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (assigned_by)
                    REFERENCES users(user_id)
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_asset_ownership_asset
            ON asset_ownership(asset_id)
        """)

        # Asset Assistance Records
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS asset_assistance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                asset_id TEXT NOT NULL,
                incident_id TEXT,
                source TEXT NOT NULL CHECK(
                    source IN ('REAL', 'SIMULATION')
                ),
                action_type TEXT NOT NULL CHECK(
                    action_type IN (
                        'REPORT', 'COMMENT', 'RECOMMEND'
                    )
                ),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users(user_id)
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_asset_assistance_asset
            ON asset_assistance(asset_id, source)
        """)

        # Database Migration
        cursor.execute("PRAGMA table_info(events)")

        existing_columns = set()

        for column in cursor.fetchall():
            existing_columns.add(column[1])

        new_columns = {
            "risk_score": "INTEGER",
            "risk_level": "TEXT",
            "action": "TEXT",
            "restricted": "INTEGER",
            "source": "TEXT NOT NULL DEFAULT 'LEGACY'"
        }

        for name, data_type in new_columns.items():

            if name not in existing_columns:

                cursor.execute(
                    f"ALTER TABLE events ADD COLUMN {name} {data_type}"
                )

        conn.commit()
        conn.close()


    # ==========================
    # Security Events
    # ==========================

    def save_event(self, event):

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO events (
                user_id,
                ip_address,
                event_type,
                details,
                timestamp,
                risk_score,
                risk_level,
                action,
                restricted,
                source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            event.user_id,
            event.ip_address,
            event.event_type,
            event.details,
            event.timestamp.isoformat(),
            event.risk_score,
            event.risk_level,
            event.action,
            event.restricted,
            event.source
        ))

        conn.commit()
        conn.close()


    def load_events(self):

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                user_id,
                ip_address,
                event_type,
                details,
                timestamp,
                risk_score,
                risk_level,
                action,
                restricted,
                source
            FROM events
            ORDER BY id ASC
        """)

        events = cursor.fetchall()

        conn.close()

        result = []

        for row in events:

            event = SecurityEvent(
                row[0],
                row[1],
                row[2],
                row[3],
                source=row[9]
            )

            event.timestamp = datetime.fromisoformat(
                row[4]
            )

            event.risk_score = row[5]
            event.risk_level = row[6]
            event.action = row[7]

            event.restricted = (
                bool(row[8])
                if row[8] is not None
                else None
            )

            result.append(event)

        return result


    # ==========================
    # Restricted Users
    # ==========================

    def save_restriction(self, user_id):

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO restricted_users (
                user_id,
                restricted_at
            )
            VALUES (?, ?)
            ON CONFLICT(user_id) DO NOTHING
        """, (
            user_id,
            datetime.now(timezone.utc).isoformat()
        ))

        conn.commit()
        conn.close()


    def remove_restriction(self, user_id):

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            DELETE FROM restricted_users
            WHERE user_id = ?
        """, (user_id,))

        conn.commit()
        conn.close()


    def load_restrictions(self):

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT user_id
            FROM restricted_users
        """)

        rows = cursor.fetchall()

        conn.close()

        result = set()

        for row in rows:
            result.add(row[0])

        return result


    # ==========================
    # Audit Logs
    # ==========================

    def save_audit_log(
        self,
        user_id,
        action,
        source,
        reason=""
    ):

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO audit_logs (
                user_id,
                action,
                source,
                reason,
                timestamp
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_id,
            action,
            source,
            reason,
            datetime.now(timezone.utc).isoformat()
        ))

        conn.commit()
        conn.close()


    def load_audit_logs(self):

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                id,
                user_id,
                action,
                source,
                reason,
                timestamp
            FROM audit_logs
            ORDER BY id DESC
        """)

        rows = cursor.fetchall()

        conn.close()

        result = []

        for row in rows:

            result.append({
                "id": row[0],
                "user_id": row[1],
                "action": row[2],
                "source": row[3],
                "reason": row[4],
                "timestamp": row[5]
            })

        return result


    # ==========================
    # User Accounts
    # ==========================

    def create_user(
        self,
        user_id,
        password_hash,
        role
    ):

        from backend.auth.permissions import ROLES

        if role not in ROLES:

            raise ValueError("Invalid user role")

        if not user_id or not password_hash:

            raise ValueError("Invalid user credentials")

        # Reserve demo identities for simulation only
        if user_id.lower().startswith("demo_"):

            raise ValueError(
                "The demo_ prefix is reserved for simulation"
            )

        conn = self.connect()
        cursor = conn.cursor()

        try:

            cursor.execute("""
                INSERT INTO users (
                    user_id,
                    password_hash,
                    role,
                    created_at
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO NOTHING
            """, (
                user_id,
                password_hash,
                role,
                datetime.now(timezone.utc).isoformat()
            ))

            created = cursor.rowcount == 1

            conn.commit()

            return created

        finally:

            conn.close()


    def get_user(self, user_id):

        conn = self.connect()
        cursor = conn.cursor()

        try:

            cursor.execute("""
                SELECT
                    user_id,
                    password_hash,
                    role,
                    created_at
                FROM users
                WHERE user_id = ?
            """, (user_id,))

            row = cursor.fetchone()

            if row is None:

                return None

            return {
                "user_id": row[0],
                "password_hash": row[1],
                "role": row[2],
                "created_at": row[3]
            }

        finally:

            conn.close()


    def user_exists(self, user_id):

        return self.get_user(user_id) is not None
