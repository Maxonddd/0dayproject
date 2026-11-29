from datetime import datetime, timezone

from backend.city.city_continuity_engine import CityContinuityEngine


class CityRecoveryEngine:

    def __init__(self, registry):

        self.registry = registry

        self.recovery_records = []

        self.continuity_engine = CityContinuityEngine(
            registry
        )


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
            asset.operational_status == "BACKUP_MODE"
        )

        if not recovery_required:

            return {
                "asset_id": asset_id,
                "recovered": False,
                "reason": "Asset does not require operational recovery"
            }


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

                "missing_checks": missing_checks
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

                "dependencies": unavailable_dependencies
            }


        # Save previous operational state

        previous_status = asset.operational_status

        previous_risk = asset.risk_score


        # Restore asset

        asset.isolated = False

        asset.backup_active = False

        asset.operational_status = "ONLINE"

        asset.security_status = "RECOVERED"

        asset.risk_score = 0

        asset.last_updated = datetime.now(
            timezone.utc
        )


        # Create recovery record

        record = {

            "asset_id": asset_id,

            "recovered": True,

            "checks": checks,

            "previous_status": previous_status,

            "previous_risk": previous_risk,

            "operational_status": asset.operational_status,

            "security_status": asset.security_status,

            "timestamp": asset.last_updated.isoformat()
        }

        self.recovery_records.append(record)

        return dict(record)


    def get_recovery_records(self):

        return list(self.recovery_records)