class CityImpactEngine:

    def __init__(self, registry):

        self.registry = registry

    def calculate_blast_radius(self, asset_id):

        if self.registry.get_asset(asset_id) is None:
            raise ValueError("Unknown city asset")

        visited = {asset_id}
        affected = set()

        queue = [asset_id]

        while queue:

            current_id = queue.pop(0)

            dependents = self.registry.get_dependents(
                current_id
            )

            for asset in dependents:

                if asset.asset_id not in visited:

                    visited.add(asset.asset_id)

                    affected.add(asset.asset_id)

                    queue.append(asset.asset_id)

        return affected

    def assess_incident(self, events):

        if not events:
            raise ValueError("Incident has no events")

        observed_assets = set()
        potentially_affected = set()
        affected_services = set()

        peak_risk = 0

        for event in events:

            observed_assets.add(event.asset_id)

            potentially_affected.update(
                self.calculate_blast_radius(
                    event.asset_id
                )
            )

            peak_risk = max(
                peak_risk,
                event.risk_score
            )

        potentially_affected -= observed_assets

        all_assets = (
            observed_assets | potentially_affected
        )

        critical_assets = []

        total_criticality = 0
        exposed_criticality = 0

        for asset in self.registry.get_all_assets():

            total_criticality += asset.criticality

            if asset.asset_id in all_assets:

                exposed_criticality += asset.criticality

                affected_services.add(
                    asset.asset_type
                )

                if asset.criticality >= 4:

                    critical_assets.append(
                        asset.asset_id
                    )

        exposure_percentage = (
            round(
                exposed_criticality
                / total_criticality * 100,
                2
            )
            if total_criticality > 0
            else 0
        )

        return {
            "observed_assets": sorted(observed_assets),

            "potentially_affected_assets": sorted(
                potentially_affected
            ),

            "affected_services": sorted(
                affected_services
            ),

            "critical_assets": sorted(
                critical_assets
            ),

            "total_exposed_assets": len(all_assets),

            "peak_risk_score": peak_risk,

            "exposure_percentage": exposure_percentage
        }