"""
Recovery role 1: dependency-aware recovery prioritization.

    SENTINEL_RECOVERY_PRIORITIZER=backend.recovery_group.recovery_prioritizer:DependencyAwarePrioritizer

Reuses the built-in prioritizer's stage/recommendation logic (what each
asset needs next) and replaces only the ranking formula:

  - safety_risk: a per-asset-type weight so life-critical services
    (water, power) outrank a camera or IoT sensor at equal criticality
  - cascade fan-out: assets more things depend on (blast radius) rank
    higher, since recovering them unblocks more of the queue
  - age: an asset that has been waiting the longest gets a growing boost,
    so it can't be starved indefinitely behind a stream of newer,
    higher-criticality failures
  - backup bonus: assets with backup_available get a flat bump, since
    they can be brought back online faster via failover

Assets blocked by an unavailable dependency still always sort after the
dependency that blocks them - same topological rule as the built-in.
"""

from datetime import datetime, timezone

from backend.integration.plugins import BuiltInRecoveryPrioritizer

SAFETY_RISK = {
    "WATER": 1.0,
    "POWER": 1.0,
    "TRAFFIC": 0.9,
    "MUNICIPAL_IT": 0.7,
    "COMMS": 0.7,
    "IOT": 0.4,
    "CCTV": 0.3,
}

W_CRIT = 3.0
W_CASCADE = 1.5
W_SAFETY = 2.0
W_AGE = 1.0
BACKUP_BONUS = 5.0
STARVATION_WINDOW_SECONDS = 15 * 60


class DependencyAwarePrioritizer(BuiltInRecoveryPrioritizer):

    name = "recovery_group:dependency_aware"

    def prioritize(self, engine):
        items = super().prioritize(engine)
        now = datetime.now(timezone.utc)

        for item in items:
            asset = engine.registry.get_asset(item.asset_id)
            dependents = engine.impact_engine.calculate_blast_radius(asset.asset_id)
            age_seconds = (now - asset.last_updated).total_seconds()
            age_factor = min(1.0, max(0.0, age_seconds) / STARVATION_WINDOW_SECONDS)

            score = (
                W_CRIT * asset.criticality
                + W_CASCADE * len(dependents)
                + W_SAFETY * SAFETY_RISK.get(asset.asset_type, 0.5) * (asset.risk_score / 100)
                + W_AGE * age_factor
            )
            if asset.backup_available:
                score += BACKUP_BONUS

            item.priority = round(score, 2)

        items.sort(key=lambda i: (1 if i.blocked_by else 0, -i.priority))
        for rank, item in enumerate(items, start=1):
            item.rank = rank
        return items
