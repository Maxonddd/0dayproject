from datetime import datetime, timezone
from uuid import uuid4


class CityEvent:

    def __init__(
        self,
        asset_id,
        event_type,
        source_ip=None,
        destination_ip=None,
        details="",
        telemetry=None
    ):

        self.event_id = str(uuid4())

        self.asset_id = asset_id
        self.event_type = event_type

        self.source_ip = source_ip
        self.destination_ip = destination_ip

        self.details = details

        self.telemetry = (
            dict(telemetry)
            if telemetry is not None
            else {}
        )

        self.timestamp = datetime.now(timezone.utc)

        self.risk_score = 0
        self.risk_level = "LOW"

        self.incident_id = None
        self.classification = "UNCERTAIN"
        self.risk_breakdown = {}
        self.decision = {}

    def to_dict(self):

        return {
            "event_id": self.event_id,
            "asset_id": self.asset_id,
            "event_type": self.event_type,
            "source_ip": self.source_ip,
            "destination_ip": self.destination_ip,
            "details": self.details,
            "telemetry": self.telemetry,
            "timestamp": self.timestamp.isoformat(),
            "risk_score": self.risk_score,
            "risk_level": self.risk_level,
            "classification": self.classification,
            "risk_breakdown": self.risk_breakdown,
            "decision": self.decision,
            "incident_id": self.incident_id
        }