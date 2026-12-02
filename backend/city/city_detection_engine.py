from backend.city.city_decision_engine import CityDecisionEngine


class CityDetectionEngine:

    def __init__(self, registry):

        self.registry = registry

        self.event_weights = {
            "NORMAL_ACTIVITY": 0,
            "SERVICE_TIMEOUT": 20,
            "VIDEO_STREAM_LOST": 25,
            "TELEMETRY_ANOMALY": 30,
            "INVALID_SIGNAL_STATE": 40,
            "UNUSUAL_CONNECTION": 45,
            "UNAUTHORIZED_ACCESS": 60,
            "MALICIOUS_ACTIVITY": 80
        }

    def analyze_event(self, event):

        asset = self.registry.get_asset(
            event.asset_id
        )

        if asset is None:
            raise ValueError("Unknown city asset")

        if event.event_type not in self.event_weights:
            raise ValueError("Unknown city event type")

        score = self.event_weights[event.event_type]

        # Criticality contribution
        if score > 0:

            score += asset.criticality * 5

        # Telemetry analysis
        packet_rate = event.telemetry.get(
            "packet_rate", 0
        )

        failed_connections = event.telemetry.get(
            "failed_connections", 0
        )

        if packet_rate > 1000:
            score += 15

        if failed_connections >= 10:
            score += 20

        event.risk_score = min(score, 100)

        event.risk_level = self.get_risk_level(
            event.risk_score
        )

        event.risk_breakdown = {
            "event_weight": self.event_weights[event.event_type],
            "criticality": (
                asset.criticality * 5
                if self.event_weights[event.event_type] > 0
                else 0
            ),
            "packet_rate": 15 if packet_rate > 1000 else 0,
            "failed_connections": (
                20 if failed_connections >= 10 else 0
            ),
            "total": event.risk_score
        }

        event.decision = CityDecisionEngine().evaluate(
            event, asset
        )

        event.classification = event.decision["classification"]

        return event

    def get_risk_level(self, score):

        if score >= 85:
            return "CRITICAL"

        if score >= 65:
            return "HIGH"

        if score >= 30:
            return "MEDIUM"

        return "LOW"