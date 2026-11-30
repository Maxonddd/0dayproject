from datetime import datetime, timezone
from threading import Lock

from agent.service_controller import ServiceController
from agent.threat_verifier import ThreatVerifier
from agent.scenario_evidence import ScenarioEvidence


class ActionExecutor:

    def __init__(self):

        self.controller = ServiceController()
        self.lock = Lock()
        self.threat_verifier = ThreatVerifier()
        self.scenario_evidence = ScenarioEvidence()

    def initialize(self):

        if not self.controller.start_service("PRIMARY"):

            raise RuntimeError(
                "Primary service failed to start"
            )

    def execute(
        self,
        asset_id,
        action,
        source=None,
        incident_id=None
    ):

        if asset_id != "IT-001":

            raise ValueError(
                "Asset is not managed by this agent"
            )

        allowed_actions = {

            "ACTIVATE_BACKUP_AND_ISOLATE": self.contain,

            "VERIFY_STATUS": self.verify,

            "VERIFY_THREAT_REMOVAL": lambda: (
                self.verify_threat(source, incident_id)
            ),

            "RECOVER_ASSET": lambda: (
                self.safe_recover(source, incident_id)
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
                self.controller.get_status()
            )

            return result

    def contain(self):

        checks = {
            "backup_activated": False,
            "backup_verified": False,
            "primary_isolated": False
        }

        checks["backup_activated"] = (
            self.controller.start_service("BACKUP")
        )

        checks["backup_verified"] = (
            self.controller.check_health("BACKUP")
        )

        if not all([
            checks["backup_activated"],
            checks["backup_verified"]
        ]):

            return {
                "success": False,
                "checks": checks,
                "reason": "Backup unavailable"
            }

        checks["primary_isolated"] = (
            self.controller.stop_service("PRIMARY")
        )

        checks["backup_verified"] = (
            self.controller.check_health("BACKUP")
        )

        return {
            "success": all(checks.values()),
            "checks": checks
        }

    def verify_threat(self, source, incident_id):

        result = self.threat_verifier.verify()

        result["checks"]["scenario_finished"] = (
            source == "SIMULATION"
            and bool(incident_id)
            and self.scenario_evidence.verify(incident_id)
        )

        result["success"] = all(
            result["checks"].values()
        )

        return result

    def safe_recover(self, source, incident_id):

        verification = self.verify_threat(
            source,
            incident_id
        )

        if not verification["success"]:

            return {
                "success": False,
                "reason": "Recovery safety checks failed",
                "checks": verification["checks"]
            }

        return self.recover()

    def recover(self):

        checks = {
            "primary_started": False,
            "health_check_passed": False,
            "backup_deactivated": False
        }

        checks["primary_started"] = (
            self.controller.start_service("PRIMARY")
        )

        checks["health_check_passed"] = (
            self.controller.check_health("PRIMARY")
        )

        if not all([
            checks["primary_started"],
            checks["health_check_passed"]
        ]):

            return {
                "success": False,
                "checks": checks,
                "reason": "Primary recovery failed"
            }

        checks["backup_deactivated"] = (
            self.controller.stop_service("BACKUP")
        )

        checks["health_check_passed"] = (
            self.controller.check_health("PRIMARY")
        )

        return {
            "success": all(checks.values()),
            "checks": checks
        }

    def verify(self):

        return {
            "success": True,
            "checks": self.controller.get_status()
        }

    def shutdown(self):

        self.controller.shutdown()