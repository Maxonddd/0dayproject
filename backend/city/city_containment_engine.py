from datetime import datetime, timezone


class CityContainmentEngine:

    def __init__(self, registry, impact_engine):

        self.registry = registry
        self.impact_engine = impact_engine

    def recommend_action(self, asset_id):

        asset = self.registry.get_asset(asset_id)

        if asset is None:
            raise ValueError("Unknown city asset")

        dependents = (
            self.impact_engine.calculate_blast_radius(
                asset_id
            )
        )

        if asset.isolated:
            return "ALREADY_ISOLATED"

        if asset.risk_score < 30:
            return "MONITOR"

        if asset.risk_score < 65:
            return "INVESTIGATE"

        if asset.backup_available:
            return "ACTIVATE_BACKUP_AND_ISOLATE"

        if asset.criticality >= 4 or dependents:
            return "MANUAL_REVIEW_REQUIRED"

        return "ISOLATE_ASSET"

    def contain_asset(
        self,
        asset_id,
        approved=False
    ):

        asset = self.registry.get_asset(asset_id)

        if asset is None:
            raise ValueError("Unknown city asset")

        action = self.recommend_action(asset_id)

        executed = False

        if not approved:

            return {
                "asset_id": asset_id,
                "action": action,
                "executed": False,
                "reason": "Analyst approval required"
            }

        if action == "ACTIVATE_BACKUP_AND_ISOLATE":

            asset.backup_active = True
            asset.isolated = True

            asset.operational_status = "BACKUP_MODE"
            asset.security_status = "CONTAINED"

            executed = True

        elif action == "ISOLATE_ASSET":

            asset.isolated = True

            asset.operational_status = "OFFLINE"
            asset.security_status = "CONTAINED"

            executed = True

        if executed:

            asset.last_updated = datetime.now(
                timezone.utc
            )

        return {
            "asset_id": asset_id,
            "action": action,
            "executed": executed,
            "isolated": asset.isolated,
            "backup_active": asset.backup_active,
            "operational_status": asset.operational_status,
            "security_status": asset.security_status
        }