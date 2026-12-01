"""
TEMPLATE for recovery role 1 (recovery algorithm & prioritization).

    SENTINEL_RECOVERY_PRIORITIZER=backend.integration.examples.example_recovery_prioritizer:ExamplePrioritizer

The dashboard's "Recovery priority queue" follows the order you return
(GET /integration/recovery-queue).
"""

from backend.integration.plugins import BuiltInRecoveryPrioritizer


class ExamplePrioritizer(BuiltInRecoveryPrioritizer):
    """Same as the default, but water and traffic always go first."""

    name = "example:life_safety_first"

    FIRST = {"WATER": 0, "TRAFFIC": 1}

    def prioritize(self, engine):
        items = super().prioritize(engine)
        def key(item):
            asset = engine.registry.get_asset(item.asset_id)
            return (1 if item.blocked_by else 0, self.FIRST.get(asset.asset_type, 9), -item.priority)
        items.sort(key=key)
        for n, item in enumerate(items):
            item.rank = n + 1
        return items
