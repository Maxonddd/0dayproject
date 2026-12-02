from contextlib import closing

from backend.database.db_manager import DatabaseManager
from backend.auth.permissions import (
    GLOBAL_ROLES,
    ASSET_SCOPED_ROLES as SCOPED_ROLES,
    has_permission
)


class AssetOwnership:
    """Which city systems an ASSET_OWNER / ASSET_OPERATOR may see (PR #14)."""

    def __init__(self, db=None):
        self.db = db or DatabaseManager()

    def get_assets(self, user_id):

        with closing(self.db.connect()) as conn:
            rows = conn.execute("""
                SELECT asset_id
                FROM asset_ownership
                WHERE user_id = ?
                ORDER BY asset_id
            """, (user_id,)).fetchall()

        return [row[0] for row in rows]

    def can_access(self, user_id, asset_id,
                   permission="asset:read"):

        with closing(self.db.connect()) as conn:

            user = conn.execute("""
                SELECT role
                FROM users
                WHERE user_id = ?
            """, (user_id,)).fetchone()

            if user is None:
                return False

            role = user[0]

            if not has_permission(role, permission):
                return False

            if role in GLOBAL_ROLES:
                return True

            if role not in SCOPED_ROLES:
                return False

            assignment = conn.execute("""
                SELECT 1
                FROM asset_ownership
                WHERE user_id = ?
                AND asset_id = ?
            """, (user_id, asset_id)).fetchone()

            return assignment is not None
