from backend.city.city_continuity_engine import CityContinuityEngine


class CityPriorityEngine:

    WEIGHTS = {
        "safety": 0.35,
        "essential_needs": 0.30,
        "disruption": 0.15,
        "population": 0.10,
        "dependencies": 0.10
    }

    PROFILES = {
        "WATER": (5, 5, 5),
        "POWER": (5, 5, 5),
        "TRAFFIC": (5, 4, 5),
        "MUNICIPAL_IT": (4, 4, 4),
        "CCTV": (3, 2, 3),
        "IOT": (2, 1, 2)
    }

    def __init__(self, registry):
        self.registry = registry

        # Used to detect assets that are down because
        # something they depend on is down
        self.continuity_engine = CityContinuityEngine(
            registry
        )

    def get_dependents(self, asset_id):

        visited = {asset_id}
        stack = [asset_id]

        while stack:
            current = stack.pop()

            for asset in self.registry.get_dependents(current):

                if asset.asset_id not in visited:
                    visited.add(asset.asset_id)
                    stack.append(asset.asset_id)

        visited.remove(asset_id)

        return visited

    def calculate_priority(self, asset):

        safety, needs, population = self.PROFILES.get(
            asset.asset_type, (3, 3, 3)
        )

        if asset.operational_status == "OFFLINE":
            disruption = 5

        elif asset.backup_active:
            disruption = 3

        elif asset.isolated:
            disruption = 5

        elif not self.continuity_engine.is_available(
            asset.asset_id
        ):
            # The asset itself is fine, but a system it
            # depends on is down, so its service is lost
            disruption = 4

        else:
            disruption = 0

        dependencies = min(
            5, len(self.get_dependents(asset.asset_id))
        )

        criteria = {
            "safety": safety,
            "essential_needs": needs,
            "disruption": disruption,
            "population": population,
            "dependencies": dependencies
        }

        breakdown = {
            key: round(value * self.WEIGHTS[key] * 20, 2)
            for key, value in criteria.items()
        }

        return {
            "asset_id": asset.asset_id,
            "name": asset.name,
            "cyber_risk_score": asset.risk_score,
            "recovery_priority_score": round(
                sum(breakdown.values()), 2
            ),
            "criteria": criteria,
            "breakdown": breakdown
        }

    def get_priorities(self):

        results = []

        for asset in self.registry.get_all_assets():

            if (
                asset.isolated
                or asset.backup_active
                or asset.operational_status != "ONLINE"
                or not self.continuity_engine.is_available(
                    asset.asset_id
                )
            ):
                results.append(
                    self.calculate_priority(asset)
                )

        results.sort(
            key=lambda item: (
                -item["recovery_priority_score"],
                item["asset_id"]
            )
        )

        for index, item in enumerate(results):
            item["recovery_rank"] = index + 1

        return results