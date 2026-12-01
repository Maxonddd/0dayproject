"""
TEMPLATE for the risk assessment group.

Copy this file into your own module (e.g. backend/risk_group/scorer.py),
implement `score`, then start the backend with:

    SENTINEL_RISK_SCORER=backend.risk_group.scorer:MyRiskScorer

Return a RiskAssessment (or a plain int 0-100, or None to keep the default score).
"""

from backend.integration.contracts import RiskAssessment
from backend.integration.plugins import RiskScorer


class ExampleRiskScorer(RiskScorer):

    name = "example:critical_infra_boost"

    def score(self, event, asset):
        # The default detection engine already scored the event:
        base = event.risk_score
        reasons = [f"base {base} from {event.event_type}"]

        # Example rule: attacks on water / traffic are more dangerous.
        if asset.asset_type in ("WATER", "TRAFFIC") and base >= 30:
            base += 10
            reasons.append(f"+10 life-critical service ({asset.asset_type})")

        if event.source_ip and event.source_ip.startswith("192.0.2."):
            base += 5
            reasons.append("+5 known hostile range")

        return RiskAssessment(risk_score=min(base, 100), reasons=reasons)
