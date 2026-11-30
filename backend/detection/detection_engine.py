
from datetime import datetime, timezone


class DetectionEngine:

    def __init__(self, collector):
        self.collector = collector
        self.time_window = 60
        self.failure_threshold = 5

    def get_recent_events(self, user_id, source=None):

        now = datetime.now(timezone.utc)
        events = []

        for event in self.collector.get_events_by_user(user_id):

            if source is not None and event.source != source:
                continue

            elapsed = (now - event.timestamp).total_seconds()

            if 0 <= elapsed <= self.time_window:
                events.append(event)

        return sorted(
            events,
            key=lambda event: event.timestamp
        )

    def detect_brute_force(self, user_id, source=None):

        events = self.get_recent_events(user_id, source)
        count = 0

        for event in events:

            if event.event_type == "LOGIN_FAILED":
                count += 1

        return count >= self.failure_threshold

    def detect_account_takeover(self, user_id, source=None):

        events = self.get_recent_events(user_id, source)
        failures_by_ip = {}

        for event in events:

            ip = event.ip_address

            if not ip:
                continue

            key = (event.source, ip)

            if event.event_type == "LOGIN_FAILED":

                failures_by_ip[key] = (
                    failures_by_ip.get(key, 0) + 1
                )

            elif event.event_type == "LOGIN_SUCCESS":

                if failures_by_ip.get(key, 0) >= self.failure_threshold:
                    return True

                failures_by_ip[key] = 0

        return False
