from datetime import datetime, timezone


class CityMonitoring:

    def __init__(self):

        self.continuity_history = []
        self.action_history = []


    def record_continuity(self, continuity, reason):

        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "continuity_score": continuity["continuity_score"],
            "unavailable_assets": list(
                continuity["unavailable_assets"]
            ),
            # systems kept running on their backup (downtime avoided)
            "backup_assets": list(
                continuity.get("backup_assets", [])
            ),
            "reason": reason
        }

        self.continuity_history.append(record)


    def record_action(self, asset_id, action, result):

        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": asset_id,
            "action": action,
            "success": bool(
                result.get("executed", result.get("recovered", False))
            ),
            "continuity_before": result["continuity_before"][
                "continuity_score"
            ],
            "continuity_after": result["continuity_after"][
                "continuity_score"
            ],
            "reason": result.get("reason", "")
        }

        self.action_history.append(record)


    def get_continuity_history(self):

        return list(self.continuity_history)


    def get_action_history(self):

        return list(self.action_history)
