class CityContinuityEngine:

    def __init__(self, registry):

        self.registry = registry

    def is_available(self, asset_id, visited=None):

        if visited is None:
            visited = set()

        if asset_id in visited:
            return False

        asset = self.registry.get_asset(asset_id)

        if asset is None:
            return False

        if asset.operational_status == "OFFLINE":
            return False

        if asset.isolated and not asset.backup_active:
            return False

        if asset.operational_status not in (
            "ONLINE",
            "BACKUP_MODE"
        ):
            return False

        visited = visited | {asset_id}

        for dependency_id in asset.dependencies:

            if not self.is_available(
                dependency_id,
                visited
            ):
                return False

        return True

    def calculate_continuity(self):

        total_weight = 0
        available_weight = 0

        online_assets = []
        backup_assets = []
        unavailable_assets = []

        for asset in self.registry.get_all_assets():

            total_weight += asset.criticality

            if self.is_available(asset.asset_id):

                available_weight += asset.criticality

                if asset.backup_active:

                    backup_assets.append(
                        asset.asset_id
                    )

                else:

                    online_assets.append(
                        asset.asset_id
                    )

            else:

                unavailable_assets.append(
                    asset.asset_id
                )

        continuity_score = (
            round(
                available_weight / total_weight * 100,
                2
            )
            if total_weight > 0
            else 0
        )

        return {
            "continuity_score": continuity_score,
            "online_assets": online_assets,
            "backup_assets": backup_assets,
            "unavailable_assets": unavailable_assets,
            "total_assets": len(
                self.registry.get_all_assets()
            ),
            "total_weight": total_weight,
            "available_weight": available_weight
        }