from lab.database_recovery import (
    create_snapshot,
    discard_snapshot,
    restore_database
)
from datetime import datetime, timezone
from threading import Lock

from agent.service_controller import ServiceController
from agent.threat_verifier import ThreatVerifier
from agent.scenario_evidence import ScenarioEvidence

from lab.database_sync import (
    pause_sync,
    resume_sync,
    is_sync_paused
)


class ActionExecutor:

    MANAGED_ASSETS = (
        "IT-001",
        "CAM-001",
        "CAM-002",
        "IOT-002"
    )

    DATABASE_ASSETS = {
        "CAM-001",
        "CAM-002",
        "IOT-002"
    }

    def __init__(self):

        self.controllers = {
            asset: ServiceController(asset)
            for asset in self.MANAGED_ASSETS
        }

        self.verifiers = {
            asset: ThreatVerifier(asset)
            for asset in self.MANAGED_ASSETS
        }

        self.controller = self.controllers["IT-001"]
        self.threat_verifier = self.verifiers["IT-001"]

        self.lock = Lock()
        self.scenario_evidence = ScenarioEvidence()

    def initialize(self):

        for asset_id, controller in self.controllers.items():

            if not self.verifiers[asset_id].verify_integrity():
                raise RuntimeError(
                    f"{asset_id}: Integrity verification failed"
                )

            if controller.port_open("PRIMARY"):
                raise RuntimeError(
                    f"{asset_id}: Primary port occupied"
                )

            if controller.port_open("BACKUP"):
                raise RuntimeError(
                    f"{asset_id}: Backup port occupied"
                )

        started = []

        try:

            for asset_id, controller in self.controllers.items():

                started.append(controller)

                if not controller.start_service("PRIMARY"):
                    raise RuntimeError(
                        f"{asset_id}: Primary startup failed"
                    )

                if asset_id in self.DATABASE_ASSETS:

                    if not controller.check_database("PRIMARY"):
                        raise RuntimeError(
                            f"{asset_id}: Database unavailable"
                        )

                print(f"[READY] {asset_id} PRIMARY")

        except Exception:

            for controller in reversed(started):
                controller.shutdown()

            raise

    def execute(
        self,
        asset_id,
        action,
        source=None,
        incident_id=None
    ):

        if asset_id not in self.MANAGED_ASSETS:
            raise ValueError("Unauthorized asset")

        if source not in {"REAL", "SIMULATION"}:
            raise ValueError("Unsupported execution source")

        if source == "REAL" and action not in {
            "ACTIVATE_BACKUP_AND_ISOLATE",
            "VERIFY_STATUS"
        }:
            raise ValueError(
                "Real recovery requires independent verification"
            )

        allowed_actions = {

            "ACTIVATE_BACKUP_AND_ISOLATE":
                lambda: self.contain(asset_id),

            "VERIFY_STATUS":
                lambda: self.verify(asset_id),

            "VERIFY_THREAT_REMOVAL":
                lambda: self.verify_threat(
                    source, incident_id, asset_id
                ),

            "RECOVER_ASSET":
                lambda: self.safe_recover(
                    source, incident_id, asset_id
                )
        }

        if action not in allowed_actions:
            raise ValueError("Unsupported action")

        with self.lock:

            try:

                result = allowed_actions[action]()

            except Exception as error:

                result = {
                    "success": False,
                    "error": str(error)
                }

            result["asset_id"] = asset_id
            result["action"] = action

            result["timestamp"] = datetime.now(
                timezone.utc
            ).isoformat()

            result["service_status"] = (
                self.controllers[asset_id].get_status()
            )

            return result

    def contain(self, asset_id="IT-001"):

        controller = self.controllers[asset_id]
        verifier = self.verifiers[asset_id]

        checks = {
            "backup_activated": False,
            "backup_verified": False,
            "primary_isolated": False
        }

        if not verifier.verify_integrity():

            return {
                "success": False,
                "reason": "Service integrity check failed",
                "checks": checks
            }

        if asset_id in self.DATABASE_ASSETS:

            checks["sync_paused"] = (
                pause_sync(asset_id)
                and is_sync_paused(asset_id)
            )

            if not checks["sync_paused"]:

                return {
                    "success": False,
                    "checks": checks
                }

        checks["backup_activated"] = (
            controller.start_service("BACKUP")
        )

        checks["backup_verified"] = (
            controller.check_health("BACKUP")
        )

        if asset_id in self.DATABASE_ASSETS:

            checks["backup_database_verified"] = (
                verifier.verify_backup_database()
            )

        if not all(
            value for key, value in checks.items()
            if key != "primary_isolated"
        ):

            return {
                "success": False,
                "reason": "Backup verification failed",
                "checks": checks
            }

        checks["primary_isolated"] = (
            controller.stop_service("PRIMARY")
        )

        checks["backup_verified"] = (
            controller.check_health("BACKUP")
        )

        if asset_id in self.DATABASE_ASSETS:

            checks["backup_database_verified"] = (
                verifier.verify_backup_database()
            )

            # Freeze the clean backup now (sync is paused): recovery
            # restores the primary database from this signed snapshot.
            checks["recovery_snapshot"] = False

            if all(
                value for key, value in checks.items()
                if key != "recovery_snapshot"
            ):
                try:
                    create_snapshot(asset_id)
                    checks["recovery_snapshot"] = True
                except (RuntimeError, OSError):
                    checks["recovery_snapshot"] = False

        return {
            "success": all(checks.values()),
            "checks": checks
        }

    def verify_threat(
        self,
        source,
        incident_id,
        asset_id="IT-001"
    ):

        result = self.verifiers[asset_id].verify()

        result["checks"]["scenario_finished"] = (
            source == "SIMULATION"
            and bool(incident_id)
            and self.scenario_evidence.verify(incident_id)
        )

        if asset_id in self.DATABASE_ASSETS:

            result["checks"]["sync_paused"] = (
                is_sync_paused(asset_id)
            )

        result["success"] = all(
            result["checks"].values()
        )

        return result

    def safe_recover(
        self,
        source,
        incident_id,
        asset_id="IT-001"
    ):

        verification = self.verify_threat(
            source,
            incident_id,
            asset_id
        )

        if not verification["success"]:
            return {
                "success": False,
                "reason": "Recovery safety checks failed",
                "checks": verification["checks"]
            }

        return self.recover(asset_id)

    def recover(self, asset_id="IT-001"):

        controller = self.controllers[asset_id]
        verifier = self.verifiers[asset_id]

        checks = {
            "primary_started": False,
            "health_check_passed": False,
            "backup_deactivated": False
        }

        evidence = None

        if asset_id in self.DATABASE_ASSETS:

            if not is_sync_paused(asset_id):
                raise RuntimeError("Sync must be paused")

            if not verifier.verify_primary_offline():
                raise RuntimeError("Primary still active")

            if not verifier.verify_backup():
                raise RuntimeError("Backup unavailable")

            evidence = restore_database(asset_id)

            checks["database_restored"] = (
                evidence["success"]
            )

            checks["database_verified"] = False
            checks["sync_resumed"] = False

            if not checks["database_restored"]:
                return {
                    "success": False,
                    "checks": checks
                }

        checks["primary_started"] = (
            controller.start_service("PRIMARY")
        )

        checks["health_check_passed"] = (
            controller.check_health("PRIMARY")
        )

        if asset_id in self.DATABASE_ASSETS:

            checks["database_verified"] = (
                controller.check_database("PRIMARY")
            )

        if not all(
            value for key, value in checks.items()
            if key not in {
                "backup_deactivated",
                "sync_resumed"
            }
        ):
            return {
                "success": False,
                "reason": "Primary recovery failed",
                "checks": checks,
                "evidence": evidence
            }

        checks["backup_deactivated"] = (
            controller.stop_service("BACKUP")
        )

        checks["health_check_passed"] = (
            controller.check_health("PRIMARY")
        )

        if asset_id in self.DATABASE_ASSETS:

            checks["database_verified"] = (
                controller.check_database("PRIMARY")
            )

            if all(
                value for key, value in checks.items()
                if key != "sync_resumed"
            ):

                checks["sync_resumed"] = (
                    resume_sync(asset_id)
                    and not is_sync_paused(asset_id)
                )

                # The snapshot belongs to this incident only.
                if checks["sync_resumed"]:
                    discard_snapshot(asset_id)

        return {
            "success": all(checks.values()),
            "checks": checks,
            "evidence": evidence
        }

    def verify(self, asset_id="IT-001"):

        return {
            "success": True,
            "checks": (
                self.controllers[asset_id].get_status()
            )
        }

    def shutdown(self):

        for controller in self.controllers.values():
            controller.shutdown()

        for verifier in self.verifiers.values():
            verifier.close()
