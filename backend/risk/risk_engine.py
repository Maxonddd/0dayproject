
class RiskEngine:

    def __init__(self, detector):
        self.detector = detector

    def calculate_risk(self, user_id, source=None):

        score = 0

        if self.detector.detect_brute_force(
            user_id, source
        ):
            score += 40

        if self.detector.detect_account_takeover(
            user_id, source
        ):
            score += 40

        return min(score, 100)

    def get_risk_level(self, user_id, source=None):

        score = self.calculate_risk(
            user_id, source
        )

        if score >= 70:
            return "HIGH"

        elif score >= 30:
            return "MEDIUM"

        return "LOW"
