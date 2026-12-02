class CityDecisionEngine:

    CYBER_EVENTS = {
        "UNAUTHORIZED_ACCESS",
        "MALICIOUS_ACTIVITY"
    }

    OPERATIONAL_EVENTS = {
        "SERVICE_TIMEOUT",
        "VIDEO_STREAM_LOST"
    }

    def classify(self, event):

        telemetry = event.telemetry

        suspicious = (
            telemetry.get("packet_rate", 0) > 1000
            or telemetry.get("failed_connections", 0) >= 10
        )

        if event.event_type in self.CYBER_EVENTS:
            return "CYBER"

        if suspicious:
            return "UNCERTAIN"

        if event.event_type == "NORMAL_ACTIVITY":
            return "NORMAL"

        if event.event_type in self.OPERATIONAL_EVENTS:
            return "OPERATIONAL"

        return "UNCERTAIN"

    def evaluate(self, event, asset):

        category = self.classify(event)
        risk = event.risk_score

        if category == "NORMAL":
            action = "MONITOR"
            reason = "No suspicious indicators"

        elif category == "OPERATIONAL":
            action = "OPERATIONAL_REVIEW"
            reason = "Operational fault without direct cyber evidence"

        elif category == "UNCERTAIN":
            action = "INVESTIGATE"
            reason = "Insufficient evidence for cyber attribution"

        elif risk < 65:
            action = "INVESTIGATE"
            reason = "Cyber indicators below containment threshold"

        elif not asset.backup_available:
            action = "MANUAL_REVIEW_REQUIRED"
            reason = "Backup unavailable"

        else:
            action = "REVIEW_CONTAINMENT"
            reason = "High-risk cyber indicators; approval required"

        return {
            "classification": category,
            "risk_score": risk,
            "recommended_action": action,
            "reason": reason,
            "asset_criticality": asset.criticality,
            "backup_available": asset.backup_available,
            "human_approval_required": True,
            "classification_method": "RULE_BASED"
        }
