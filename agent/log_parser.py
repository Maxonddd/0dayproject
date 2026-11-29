import re


class LogParser:

    def parse(self, line):

        failed = re.search(
            r"Failed password for (?:invalid user )?(\S+) from (\S+)",
            line
        )

        if failed:
            return {
                "user_id": failed.group(1),
                "ip_address": failed.group(2),
                "event_type": "LOGIN_FAILED",
                "details": line.strip()
            }

        success = re.search(
            r"Accepted password for (\S+) from (\S+)",
            line
        )

        if success:
            return {
                "user_id": success.group(1),
                "ip_address": success.group(2),
                "event_type": "LOGIN_SUCCESS",
                "details": line.strip()
            }

        return None