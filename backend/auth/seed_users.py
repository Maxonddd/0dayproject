from getpass import getpass

from backend.auth.auth_manager import AuthManager
from backend.database.db_manager import DatabaseManager


def create_account(db, auth, user_id, role):

    if db.user_exists(user_id):

        print(f"[SKIPPED] {user_id} already exists")
        return

    print(f"\nCreating account: {user_id}")
    print(f"Role: {role}")

    while True:

        password = getpass("Enter password: ")

        if len(password) < 12:

            print("Password must contain at least 12 characters")
            continue

        confirmation = getpass("Confirm password: ")

        if password != confirmation:

            print("Passwords do not match")
            continue

        break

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

    create_account(
        db,
        auth,
        "soc_admin",
        "SOC_ANALYST"
    )

    create_account(
        db,
        auth,
        "employee_01",
        "ASSET_OPERATOR"
    )

    print("\n=== Account Setup Completed ===")


if __name__ == "__main__":

    main()