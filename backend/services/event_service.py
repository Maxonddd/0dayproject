
from threading import RLock

from backend.models.security_event import SecurityEvent


class EventService:

    def __init__(
        self,
        collector,
        risk_engine,
        response_engine,
        db
    ):

        self.collector = collector
        self.risk_engine = risk_engine
        self.response_engine = response_engine
        self.db = db

        self.lock = RLock()

    def process_event(
        self,
        user_id,
        ip_address,
        event_type,
        details="",
        source="LEGACY"
    ):

        with self.lock:

            event = SecurityEvent(
                user_id,
                ip_address,
                event_type,
                details,
                source=source
            )

            self.collector.add_event(event)

            event.risk_score = (
                self.risk_engine.calculate_risk(
                    user_id,
                    source
                )
            )

            event.risk_level = (
                self.risk_engine.get_risk_level(
                    user_id,
                    source
                )
            )

            event.action = self.response_engine.respond(
                user_id,
                allow_restriction=(source == "SIMULATOR"),
                source=source
            )

            event.restricted = (
                self.response_engine.is_restricted(
                    user_id
                )
            )

            self.db.save_event(event)

            return event
