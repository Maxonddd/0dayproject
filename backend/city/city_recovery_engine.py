from datetime import datetime, timezone

from backend.city.city_continuity_engine import CityContinuityEngine


class CityRecoveryEngine:

    def __init__(self, registry):

        self.registry = registry

        self.recovery_records = []

        self.continuity_engine = CityContinuityEngine(
            registry
        )


    # ------------------------------------------------------
    # Recovery execution: the explicit steps that bring an
    # asset back, in order. Restoring from backup happens
    # while the asset is still isolated; failback to the
    # primary system happens once it is running again.
    # ------------------------------------------------------

    EXECUTION_STEPS = (
        ("restore_from_backup", "Restore from backup"),
        ("lift_isolation", "Lift isolation"),
        ("return_to_operation", "Return to operation"),
        ("failback_to_primary", "Switch back from backup to primary"),
        ("update_status", "Update system status"),
    )


    def plan_execution(self, asset):
        """Which execution steps this asset needs, and why.
        Does not change the asset."""

        attacked = asset.security_status not in ("NORMAL", "RECOVERED")

        reasons = {
            "restore_from_backup": (
                attacked,
                f"Security status {asset.security_status}: restore clean data and configuration from the last known-good backup"
                if attacked else "No compromise detected, current data is kept"
            ),
            "lift_isolation": (
                asset.isolated,
                "Reconnect the asset to the city network"
                if asset.isolated else "Asset is not isolated"
            ),
            "return_to_operation": (
                asset.operational_status != "ONLINE",
                f"{asset.operational_status} -> ONLINE"
                if asset.operational_status != "ONLINE" else "Already online"
            ),
            "failback_to_primary": (
                asset.backup_active,
                "Move the service off the backup system back to the primary"
                if asset.backup_active else "No backup system was active"
            ),
            "update_status": (
                True,
                "Security status -> RECOVERED, risk score -> 0, recovery recorded"
            ),
        }

        return [
            {
                "step": number,
                "key": key,
                "label": label,
                "required": reasons[key][0],
                "detail": reasons[key][1],
                "status": "pending" if reasons[key][0] else "skipped",
            }
            for number, (key, label) in enumerate(self.EXECUTION_STEPS, start=1)
        ]


    def get_execution_plan(self, asset_id):

        asset = self.registry.get_asset(asset_id)

        if asset is None:
            raise ValueError(f"Unknown asset: {asset_id}")

        return {
            "asset_id": asset_id,
            "steps": self.plan_execution(asset),
        }


    def recover_asset(
        self,
        asset_id,
        threat_removed=False,
        integrity_verified=False,
        health_check_passed=False,
        approved=False
    ):

        asset = self.registry.get_asset(asset_id)

        if asset is None:

            raise ValueError(
                f"Unknown asset: {asset_id}"
            )


        # Check whether recovery is required

        recovery_required = (
            asset.isolated or
            asset.operational_status == "OFFLINE" or
            asset.operational_status == "BACKUP_MODE" or
            asset.security_status not in ("NORMAL", "RECOVERED")
        )

        if not recovery_required:

            return {
                "asset_id": asset_id,
                "recovered": False,
                "reason": "Asset does not require operational recovery"
            }

        execution = self.plan_execution(asset)


        # Recovery verification

        checks = {

            "threat_removed": threat_removed,

            "integrity_verified": integrity_verified,

            "health_check_passed": health_check_passed,

            "analyst_approved": approved
        }

        missing_checks = []

        for check, passed in checks.items():

            if not passed:

                missing_checks.append(check)


        if missing_checks:

            return {

                "asset_id": asset_id,

                "recovered": False,

                "reason": "Recovery checks incomplete",

                "missing_checks": missing_checks,

                "execution": execution
            }


        # Verify infrastructure dependencies

        unavailable_dependencies = []

        for dependency_id in asset.dependencies:

            if not self.continuity_engine.is_available(
                dependency_id
            ):

                unavailable_dependencies.append(
                    dependency_id
                )


        if unavailable_dependencies:

            return {

                "asset_id": asset_id,

                "recovered": False,

                "reason": "Dependencies unavailable",

                "dependencies": unavailable_dependencies,

                "execution": execution
            }


        # Save previous operational state

        previous_status = asset.operational_status

        previous_risk = asset.risk_score


        # Execute the recovery steps in order

        steps = {step["key"]: step for step in execution}

        if steps["restore_from_backup"]["required"]:
            # Simulated: the clean image is restored while the
            # asset is still isolated from the network.
            steps["restore_from_backup"]["status"] = "done"

        if asset.isolated:
            asset.isolated = False
            steps["lift_isolation"]["status"] = "done"

        if asset.operational_status != "ONLINE":
            asset.operational_status = "ONLINE"
            steps["return_to_operation"]["status"] = "done"

        if asset.backup_active:
            asset.backup_active = False
            steps["failback_to_primary"]["status"] = "done"

        asset.security_status = "RECOVERED"

        asset.risk_score = 0

        asset.last_updated = datetime.now(
            timezone.utc
        )

        steps["update_status"]["status"] = "done"


        # Create recovery record

        record = {

            "asset_id": asset_id,

            "recovered": True,

            "checks": checks,

            "previous_status": previous_status,

            "previous_risk": previous_risk,

            "operational_status": asset.operational_status,

            "security_status": asset.security_status,

            "execution": execution,

            "timestamp": asset.last_updated.isoformat()
        }

        self.recovery_records.append(record)

        return dict(record)


    def get_recovery_records(self):

        return list(self.recovery_records)