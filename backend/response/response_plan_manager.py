from uuid import uuid4
from datetime import datetime, timezone


class ResponsePlanManager:

    ALLOWED_SOURCES = {
        "REAL",
        "SIMULATION"
    }

    LAB_ASSETS = {
        "IT-001"
    }

    def generate_plan(
        self,
        city,
        incident_id,
        asset_id,
        source
    ):

        if source not in self.ALLOWED_SOURCES:
            raise ValueError("Invalid event source")

        if asset_id not in self.LAB_ASSETS:
            raise ValueError("Asset is not authorized")

        incidents = city.correlator.get_incidents()

        if incident_id not in incidents:
            raise ValueError("Incident not found")

        events = incidents[incident_id]

        matching_events = [
            event for event in events
            if event.asset_id == asset_id
        ]

        if not matching_events:
            raise ValueError(
                "Asset does not belong to incident"
            )

        risk_score = max(
            event.risk_score
            for event in matching_events
        )

        if risk_score < 65:
            raise ValueError(
                "Incident requires investigation"
            )

        recommendation = (
            city.containment_engine.recommend_action(
                asset_id
            )
        )

        if recommendation != "ACTIVATE_BACKUP_AND_ISOLATE":
            raise ValueError(
                "Automated response is not supported"
            )

        steps = [
            {
                "step": 1,
                "action": "ACTIVATE_BACKUP_AND_ISOLATE",
                "description": (
                    "Activate backup and isolate primary"
                ),
                "status": "WAITING"
            },
            {
                "step": 2,
                "action": "VERIFY_STATUS",
                "description": (
                    "Verify containment and continuity"
                ),
                "status": "WAITING"
            },
            {
                "step": 3,
                "action": "VERIFY_THREAT_REMOVAL",
                "description": (
                    "Verify threat removal and integrity"
                ),
                "status": "WAITING"
            },
            {
                "step": 4,
                "action": "RECOVER_ASSET",
                "description": (
                    "Restore primary municipal service"
                ),
                "status": "WAITING"
            },
            {
                "step": 5,
                "action": "VERIFY_STATUS",
                "description": (
                    "Verify final operational status"
                ),
                "status": "WAITING"
            }
        ]

        return {
            "plan_id": str(uuid4()),
            "incident_id": incident_id,
            "asset_id": asset_id,
            "source": source,
            "risk_score": risk_score,
            "recommendation": recommendation,
            "status": "AWAITING_APPROVAL",
            "approved_by": None,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "steps": steps
        }