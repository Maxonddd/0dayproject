class CityRecoveryPlanner:
    """
    Builds a suggested, step-by-step recovery plan for the analyst.

    Order rule: an asset is restored only after every affected asset
    it depends on has been restored. Among the assets that are ready,
    the one with the highest recovery priority score goes first.

    Each step also shows the projected city continuity after it runs,
    so the analyst can see how the plan brings the city back.
    """

    def __init__(self, registry, priority_engine):

        self.registry = registry
        self.priority_engine = priority_engine


    # ---------- asset state helpers ----------

    def has_own_problem(self, asset):
        """The asset itself is down / isolated / on backup
        (as opposed to being down only because of a dependency)."""

        return (
            asset.isolated
            or asset.backup_active
            or asset.operational_status != "ONLINE"
        )


    def own_state_available(self, asset):
        """Same rules as CityContinuityEngine.is_available,
        without checking dependencies."""

        if asset.operational_status == "OFFLINE":
            return False

        if asset.isolated and not asset.backup_active:
            return False

        return asset.operational_status in (
            "ONLINE",
            "BACKUP_MODE"
        )


    # ---------- continuity projection ----------

    def projected_continuity(self, restored_ids):
        """Continuity score if the assets in restored_ids were
        fully restored. Does not change any real asset."""

        up_ids = self.available_assets(restored_ids)

        total = 0
        up = 0

        for asset in self.registry.get_all_assets():

            total += asset.criticality

            if asset.asset_id in up_ids:
                up += asset.criticality

        return round(up / total * 100, 2) if total else 0


    def available_assets(self, restored_ids):

        return {
            asset.asset_id
            for asset in self.registry.get_all_assets()
            if self.projected_is_available(
                asset.asset_id,
                restored_ids
            )
        }


    def projected_is_available(self, asset_id, restored_ids, visited=None):

        visited = visited or set()

        if asset_id in visited:
            return False

        asset = self.registry.get_asset(asset_id)

        if asset is None:
            return False

        own_ok = (
            asset_id in restored_ids
            or self.own_state_available(asset)
        )

        return own_ok and all(
            self.projected_is_available(
                dep,
                restored_ids,
                visited | {asset_id}
            )
            for dep in asset.dependencies
        )


    # ---------- recommended action text ----------

    def recommend_action(self, asset):

        if asset.isolated and asset.backup_active:
            return (
                "Verify threat removal and data integrity, "
                "restore the primary system and switch off backup"
            )

        if asset.isolated:
            return (
                "Verify threat removal and data integrity, "
                "run health checks, then lift isolation"
            )

        if asset.backup_active:
            return (
                "Run health checks on the primary system "
                "and switch back from backup"
            )

        if asset.operational_status == "OFFLINE":
            return (
                "Check for remaining malicious activity, "
                "run health checks and restart the service"
            )

        return "Run health checks and confirm normal operation"


    # ---------- ordering ----------

    def all_dependencies(self, asset_id):
        """Every asset this one depends on, directly or through
        other assets (TRF-002 -> TRF-001 -> IT-001)."""

        result = set()
        stack = [asset_id]

        while stack:

            asset = self.registry.get_asset(stack.pop())

            if asset is None:
                continue

            for dep in asset.dependencies:

                if dep not in result:
                    result.add(dep)
                    stack.append(dep)

        result.discard(asset_id)

        return result


    def build_recovery_order(self, priorities):
        """Dependency-aware order. Returns (ordered, blocked)."""

        scores = {
            item["asset_id"]: item["recovery_priority_score"]
            for item in priorities
        }

        remaining = set(scores)
        order = []

        while remaining:

            ready = []

            for asset_id in remaining:

                waiting_on = (
                    self.all_dependencies(asset_id)
                    & remaining
                )

                if not waiting_on:
                    ready.append(asset_id)

            if not ready:
                # Circular dependency - cannot order the rest safely
                break

            best = max(
                ready,
                key=lambda a: (scores[a], a)
            )

            order.append(best)
            remaining.remove(best)

        blocked = sorted(
            remaining,
            key=lambda a: -scores[a]
        )

        return order, blocked


    # ---------- the plan ----------

    def build_plan(self):

        all_priorities = self.priority_engine.get_priorities()

        by_id = {
            item["asset_id"]: item
            for item in all_priorities
        }

        # Only assets with their own problem need a recovery step.
        # Assets that are down only because of a dependency come
        # back automatically and are listed as "also restores".
        needs_step = [
            item for item in all_priorities
            if self.has_own_problem(
                self.registry.get_asset(item["asset_id"])
            )
        ]

        order, blocked = self.build_recovery_order(needs_step)

        current = self.projected_continuity(set())

        restored = set()
        before_available = self.available_assets(restored)

        steps = []

        for number, asset_id in enumerate(order, start=1):

            asset = self.registry.get_asset(asset_id)

            continuity_before = self.projected_continuity(restored)

            restored = restored | {asset_id}

            continuity_after = self.projected_continuity(restored)

            now_available = self.available_assets(restored)

            also_restores = sorted(
                a for a in now_available - before_available
                if a != asset_id
            )

            before_available = now_available

            # Earlier steps this one must wait for
            upstream = self.all_dependencies(asset_id)

            depends_on_steps = [
                dep for dep in order[:number - 1]
                if dep in upstream
            ]

            steps.append({
                "step": number,
                "asset_id": asset_id,
                "name": asset.name,
                "priority_score": by_id[asset_id][
                    "recovery_priority_score"
                ],
                "priority_rank": by_id[asset_id]["recovery_rank"],
                "action": self.recommend_action(asset),
                "after": depends_on_steps,
                "also_restores": also_restores,
                "continuity_before": continuity_before,
                "continuity_after": continuity_after,
                "continuity_gain": round(
                    continuity_after - continuity_before,
                    2
                )
            })

        return {
            "current_continuity": current,
            "projected_continuity": (
                steps[-1]["continuity_after"]
                if steps
                else current
            ),
            "steps": steps,
            "blocked_assets": blocked
        }
