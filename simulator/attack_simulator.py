
import os
import time
import re
from ipaddress import ip_address


class AttackSimulator:

    def __init__(self):

        self.log_path = os.getenv(
            "LOG_FILE_PATH",
            "agent/test_auth.log"
        )

    def validate_target(self, user_id, address):

        if not re.fullmatch(
            r"demo_[a-zA-Z0-9_]{1,64}",
            user_id
        ):

            raise ValueError(
                "Only demo_ users are allowed"
            )

        ip_address(address)

    def write_log(self, line):

        with open(self.log_path, "a") as file:
            file.write(line + "\n")

        print(f"[SIMULATOR] {line}")

    def normal_login(self, user_id, ip_address):

        self.validate_target(user_id, ip_address)

        self.write_log(
            f"Accepted password for {user_id} "
            f"from {ip_address} port 54231 ssh2"
        )

    def brute_force(
        self,
        user_id,
        ip_address,
        attempts=5
    ):

        self.validate_target(user_id, ip_address)

        if not 1 <= attempts <= 10:
            raise ValueError(
                "Attempts must be between 1 and 10"
            )

        for i in range(attempts):

            self.write_log(
                f"Failed password for {user_id} "
                f"from {ip_address} port 54231 ssh2"
            )

            time.sleep(1)

    def account_takeover(self, user_id, ip_address):

        self.validate_target(user_id, ip_address)

        self.brute_force(user_id, ip_address)
        self.normal_login(user_id, ip_address)


if __name__ == "__main__":

    simulator = AttackSimulator()

    while True:

        print("\n=== SentinelFlow Attack Simulator ===")
        print("1. Normal Login")
        print("2. Brute Force")
        print("3. Account Takeover")
        print("4. Exit")

        choice = input("Select scenario: ")

        if choice == "4":
            break

        if choice not in ("1", "2", "3"):

            print("Invalid choice")
            continue

        user_id = input(
            "Demo User ID (demo_...): "
        ).strip()

        address = input(
            "IP Address: "
        ).strip()

        try:

            simulator.validate_target(
                user_id,
                address
            )

            if choice == "1":
                simulator.normal_login(
                    user_id, address
                )

            elif choice == "2":
                simulator.brute_force(
                    user_id, address
                )

            elif choice == "3":
                simulator.account_takeover(
                    user_id, address
                )

        except ValueError as error:

            print(f"[REJECTED] {error}")
