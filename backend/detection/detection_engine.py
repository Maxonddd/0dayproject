from datetime import datetime, timezone

class DetectionEngine:

    def __init__(self, collector):
        self.collector = collector
    
    def detect_brute_force(self, user_id):
        events = self.collector.get_events_by_user(user_id)
        now = datetime.now(timezone.utc)
        count = 0

        for event in events:
            if event.event_type == "LOGIN_FAILED":
                elapsed = (now - event.timestamp).total_seconds()

                if 0 <= elapsed <= 60:
                    count += 1

        return count >= 5
    
    def detect_account_takeover(self, user_id):
        events = self.collector.get_events_by_user(user_id)
        now = datetime.now(timezone.utc)
        count = 0

        for event in events:
            elapsed = (now - event.timestamp).total_seconds()

            if 0 <= elapsed <= 60:

                if event.event_type == "LOGIN_FAILED":
                    count += 1

                elif event.event_type == "LOGIN_SUCCESS":
                    if count >= 5:
                        return True

                    count = 0

        return False