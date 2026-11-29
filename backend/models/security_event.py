from datetime import datetime, timezone


class SecurityEvent:

    def __init__(self, user_id, ip_address, event_type, details=""):
        self.user_id = user_id
        self.ip_address = ip_address
        self.event_type = event_type
        self.details = details
        self.timestamp = datetime.now(timezone.utc)
        self.risk_score = None
        self.risk_level = None
        self.action = None
        self.restricted = None

    def __str__(self):
        return (
            f"[{self.timestamp}] "
            f"User: {self.user_id} | "
            f"IP: {self.ip_address} | "
            f"Event: {self.event_type} | "
            f"Details: {self.details}"
        )