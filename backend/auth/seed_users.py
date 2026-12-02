import os
from contextlib import closing
from getpass import getpass

from backend.auth.auth_manager import AuthManager
from backend.database.db_manager import DatabaseManager


# One account per role (see backend/auth/permissions.py)
ACCOUNTS = [
    ("soc_admin", "ANALYST"),        # SOC commander: full control
    ("soc_operator", "OPERATOR"),    # SOC operator: investigate and verify
    ("field_tech_01", "FIELD_TECH"), # field technician: field tasks only
    ("city_manager", "MANAGER"),     # city manager: read-only macro view
    ("employee_01", "EMPLOYEE"),
    # PR #14: system administration and per-asset access
    ("sys_admin", "SYSTEM_ADMIN"),             # users + asset assignments
    ("asset_operator_01", "ASSET_OPERATOR"),   # own systems: report / comment
    ("asset_owner_01", "ASSET_OWNER"),         # own systems: read-only
]

# Demo assignments (the admin can change them in "Users & operator reports").
ASSET_ASSIGNMENTS = [
    ("asset_operator_01", "CAM-001"),
    ("asset_operator_01", "CAM-002"),
    ("asset_operator_01", "IOT-002"),
    ("asset_owner_01", "CAM-001"),
    ("asset_owner_01", "CAM-002"),
    ("asset_owner_01", "IOT-002"),
]


def assign_demo_assets(db):

    with closing(db.connect()) as conn:
        with conn:
            for user_id, asset_id in ASSET_ASSIGNMENTS:
                if not db.user_exists(user_id) or not db.user_exists("sys_admin"):
                    continue
                conn.execute("""
                    INSERT OR IGNORE INTO asset_ownership (
                        user_id, asset_id, assigned_by
                    ) VALUES (?, ?, 'sys_admin')
                """, (user_id, asset_id))


def create_account(db, auth, user_id, role, password=None):

    if db.user_exists(user_id):

        print(f"[SKIPPED] {user_id} already exists")
        return

    print(f"\nCreating account: {user_id}")
    print(f"Role: {role}")

    while password is None:

        password = getpass("Enter password: ")

        if len(password) < 12:

            print("Password must contain at least 12 characters")
            continue

        confirmation = getpass("Confirm password: ")

        if password != confirmation:

            print("Passwords do not match")
            continue

        break

    if len(password) < 12:

        raise SystemExit("Password must contain at least 12 characters")

    password_hash = auth.hash_password(password)

    created = db.create_user(
        user_id,
        password_hash,
        role
    )

    if created:

        print(f"[SUCCESS] {user_id} created")

    else:

        print(f"[FAILED] Could not create {user_id}")


def main():

    db = DatabaseManager()
    db.initialize()

    auth = AuthManager()

    print("\n=== SentinelFlow Account Setup ===")

    # Non-interactive: SEED_PASSWORD=... python -m backend.auth.seed_users
    # gives every missing account that password (handy for demos).
    shared = os.getenv("SEED_PASSWORD")

    for user_id, role in ACCOUNTS:

        create_account(db, auth, user_id, role, password=shared)

    assign_demo_assets(db)

    print("\n=== Account Setup Completed ===")


if __name__ == "__main__":

    main()