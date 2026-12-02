from datetime import datetime, timedelta, timezone

from backend.city.city_registry import CityRegistry
from backend.city.city_detection_engine import CityDetectionEngine
from backend.city.city_correlation_engine import CityCorrelationEngine
from backend.city.city_impact_engine import CityImpactEngine
from backend.city.city_containment_engine import CityContainmentEngine
from backend.city.city_recovery_engine import CityRecoveryEngine
from backend.city.city_continuity_engine import CityContinuityEngine
from backend.city.city_priority_engine import CityPriorityEngine
from backend.city.city_recovery_planner import CityRecoveryPlanner


class CityEngine:

    def __init__(self):

        self.registry = CityRegistry()

        self.detector = CityDetectionEngine(
            self.registry
        )

        self.correlator = CityCorrelationEngine(
            self.registry
        )

        self.impact_engine = CityImpactEngine(
            self.registry
        )

        self.containment_engine = CityContainmentEngine(
            self.registry,
            self.impact_engine
        )

        self.recovery_engine = CityRecoveryEngine(
            self.registry
        )

        self.continuity_engine = CityContinuityEngine(
            self.registry
        )

        self.priority_engine = CityPriorityEngine(
            self.registry
        )

        self.recovery_planner = CityRecoveryPlanner(
            self.registry,
            self.priority_engine
        )


    def update_operational_status(self, asset, event):

        outage_events = {
            "VIDEO_STREAM_LOST",
            "SERVICE_TIMEOUT",
            "INVALID_SIGNAL_STATE"
        }

        if event.event_type in outage_events:

            asset.operational_status = "OFFLINE"


    def process_event(self, event):

        event = self.detector.analyze_event(event)

        asset = self.registry.get_asset(
            event.asset_id
        )

        asset.risk_score = max(
            asset.risk_score,
            event.risk_score
        )

        if not asset.isolated:

            if asset.risk_score >= 65:

                asset.security_status = "HIGH_RISK"

            elif asset.risk_score >= 30:

                asset.security_status = "SUSPICIOUS"


        # Update actual simulated service availability

        self.update_operational_status(
            asset,
            event
        )

        asset.last_updated = datetime.now(
            timezone.utc
        )


        # Correlation

        event = self.correlator.correlate(event)

        impact = None

        if event.incident_id is not None:

            incidents = self.correlator.get_incidents()

            incident_events = incidents[
                event.incident_id
            ]

            impact = self.impact_engine.assess_incident(
                incident_events
            )

        elif event.risk_score >= 30:

            impact = self.impact_engine.assess_incident(
                [event]
            )


        # Response recommendation

        recommendation = (
            self.containment_engine.recommend_action(
                event.asset_id
            )
        )

        return {

            "event": event.to_dict(),

            "asset": asset.to_dict(),

            "impact": impact,

            "recommendation": recommendation,

            "continuity": self.get_continuity()
        }


    def contain_asset(
        self,
        asset_id,
        approved=False
    ):

        before = self.get_continuity()

        result = self.containment_engine.contain_asset(
            asset_id,
            approved
        )

        result["continuity_before"] = before

        result["continuity_after"] = (
            self.get_continuity()
        )

        return result


    def recover_asset(
        self,
        asset_id,
        threat_removed=False,
        integrity_verified=False,
        health_check_passed=False,
        approved=False
    ):

        before = self.get_continuity()

        result = self.recovery_engine.recover_asset(
            asset_id,
            threat_removed,
            integrity_verified,
            health_check_passed,
            approved
        )

        result = dict(result)

        result["continuity_before"] = before

        result["continuity_after"] = (
            self.get_continuity()
        )

        return result


    def get_assets(self):

        return self.registry.to_dict()


    def get_events(self):

        result = []

        for event in self.correlator.events:

            result.append(event.to_dict())

        return result


    def get_incidents(self):

        result = []

        incidents = self.correlator.get_incidents()

        for incident_id, events in incidents.items():

            impact = self.impact_engine.assess_incident(
                events
            )

            result.append({

                "incident_id": incident_id,

                "event_count": len(events),

                "impact": impact,

                "events": [
                    event.to_dict()
                    for event in events
                ]
            })

        return result


    def get_recovery_records(self):

        return self.recovery_engine.get_recovery_records()


    def get_continuity(self):

        return self.continuity_engine.calculate_continuity()


    def get_recovery_priorities(self):

        return self.priority_engine.get_priorities()


    def get_recovery_plan(self):

        return self.recovery_planner.build_plan()


    def get_city_status(self):

        return {

            "assets": self.get_assets(),

            "incidents": self.get_incidents(),

            "continuity": self.get_continuity(),

            "total_events": len(
                self.correlator.events
            ),

            "recovery_records": self.get_recovery_records(),

            "recovery_priorities": self.get_recovery_priorities(),

            "recovery_plan": self.get_recovery_plan()
        }

# SENTINELFLOW_MONITORING_EXTENSION

from backend.city.city_monitoring import CityMonitoring
from backend.city.city_telemetry_engine import CityTelemetryEngine
from backend.city.city_event import CityEvent
from backend.city.city_tasks import TaskBoard


class EnhancedCityEngine(CityEngine):

    def __init__(self):

        super().__init__()

        self.monitoring = CityMonitoring()
        self.telemetry_engine = CityTelemetryEngine()

        # Incidents an analyst closed by hand: incident_id -> closure
        self.incident_closures = {}

        # False-alarm gate (backend/city/city_verification.py)
        # incident_id -> {status, by, note, at} set by a person
        self.verification_decisions = {}
        # incident_id -> first time it counted as confirmed
        self.first_confirmed = {}
        # asset_id -> {until, note, by}: planned work, alarms there are suspect
        self.maintenance_windows = {}

        # Field tasks for technicians (backend/city/city_tasks.py)
        self.task_board = TaskBoard()

        self.monitoring.record_continuity(
            self.get_continuity(),
            "INITIAL_STATE"
        )


    def process_telemetry(
        self,
        asset_id,
        telemetry,
        source_ip=None,
        destination_ip=None
    ):

        event_type = self.telemetry_engine.classify(
            telemetry
        )

        event = CityEvent(
            asset_id=asset_id,
            event_type=event_type,
            source_ip=source_ip,
            destination_ip=destination_ip,
            details="Classified from received telemetry",
            telemetry=telemetry
        )

        return self.process_event(event)


    def process_event(self, event):

        result = super().process_event(event)

        self.monitoring.record_continuity(
            result["continuity"],
            event.event_type + ": " + event.asset_id
        )

        return result


    def contain_asset(self, asset_id, approved=False):

        result = super().contain_asset(
            asset_id,
            approved
        )

        self.monitoring.record_action(
            asset_id,
            "CONTAIN",
            result
        )

        self.monitoring.record_continuity(
            result["continuity_after"],
            "CONTAIN: " + asset_id
        )

        return result


    def recover_asset(
        self,
        asset_id,
        threat_removed=False,
        integrity_verified=False,
        health_check_passed=False,
        approved=False
    ):

        result = super().recover_asset(
            asset_id,
            threat_removed,
            integrity_verified,
            health_check_passed,
            approved
        )

        self.monitoring.record_action(
            asset_id,
            "RECOVER",
            result
        )

        self.monitoring.record_continuity(
            result["continuity_after"],
            "RECOVER: " + asset_id
        )

        return result


    def get_incidents(self):

        incidents = super().get_incidents()

        for incident in incidents:

            observed = incident["impact"]["observed_assets"]

            assets = [
                self.registry.get_asset(asset_id)
                for asset_id in observed
            ]

            unresolved = [
                asset.asset_id
                for asset in assets
                if asset.risk_score >= 30
                or asset.operational_status != "ONLINE"
                or asset.isolated
            ]

            contained = [
                asset.asset_id
                for asset in assets
                if asset.isolated
            ]

            recovered = [
                asset.asset_id
                for asset in assets
                if asset.security_status == "RECOVERED"
                and asset.risk_score == 0
                and asset.operational_status == "ONLINE"
            ]

            if not unresolved:
                status = "RESOLVED"

            elif contained or recovered:
                status = "RESPONSE_IN_PROGRESS"

            else:
                status = "UNDER_INVESTIGATION"

            closure = self.incident_closures.get(incident["incident_id"])

            if closure and incident["event_count"] > closure["event_count"]:
                # New activity after it was closed: reopen it
                incident["reopened_after_close"] = closure

            elif closure:
                status = closure["status"]
                incident["closure"] = closure

            incident["status"] = status

            incident["response_progress"] = {
                "total_assets": len(assets),
                "unresolved_assets": unresolved,
                "contained_assets": contained,
                "recovered_assets": recovered
            }

        return incidents


    CLOSE_REASONS = {
        "RESOLVED": "Handled: closed by analyst",
        "FALSE_POSITIVE": "False positive: raised by mistake",
    }


    def close_incident(self, incident_id, reason, note="", closed_by=""):
        """Close an incident by hand (handled or false positive). Every
        asset in the incident is brought back to normal operation."""

        if reason not in self.CLOSE_REASONS:
            raise ValueError("reason must be RESOLVED or FALSE_POSITIVE")

        incident = next(
            (i for i in super().get_incidents() if i["incident_id"] == incident_id),
            None
        )

        if incident is None:
            raise KeyError(incident_id)

        before = self.get_continuity()
        restored = []

        # Closing an incident (handled or false alarm) brings every
        # system involved back to a healthy, online state.
        for asset_id in incident["impact"]["observed_assets"]:
            asset = self.registry.get_asset(asset_id)
            if asset is None:
                continue
            was_affected = (
                asset.isolated or asset.backup_active
                or asset.operational_status != "ONLINE"
                or asset.risk_score > 0
                or asset.security_status not in ("NORMAL", "RECOVERED")
            )
            asset.isolated = False
            asset.backup_active = False
            asset.operational_status = "ONLINE"
            asset.security_status = "RECOVERED" if reason == "RESOLVED" else "NORMAL"
            asset.risk_score = 0
            asset.last_updated = datetime.now(timezone.utc)
            if was_affected:
                restored.append(asset_id)

        closure = {
            "status": "RESOLVED" if reason == "RESOLVED" else "FALSE_POSITIVE",
            "reason": reason,
            "label": self.CLOSE_REASONS[reason],
            "note": note,
            "closed_by": closed_by,
            "closed_at": datetime.now(timezone.utc).isoformat(),
            "event_count": incident["event_count"],
            "restored_assets": restored,
        }

        self.incident_closures[incident_id] = closure

        result = {
            "incident_id": incident_id,
            "executed": True,
            "reason": closure["label"] + (": " + note if note else ""),
            "continuity_before": before,
            "continuity_after": self.get_continuity(),
        }

        self.monitoring.record_action(
            ",".join(incident["impact"]["observed_assets"]),
            "CLOSE_INCIDENT_" + reason,
            result
        )

        self.monitoring.record_continuity(
            result["continuity_after"],
            "CLOSE_INCIDENT: " + incident_id[:8]
        )

        return {**result, "closure": closure}


    # ------------------------------------------------------------------
    # Verification (false-alarm gate), field tasks, maintenance
    # ------------------------------------------------------------------

    def get_verifications(self):
        from backend.city.city_verification import assess_all
        verifications = assess_all(self)
        self.task_board.sync(self, verifications)
        return verifications

    def decide_verification(self, incident_id, status, by, note=""):
        if status not in ("CONFIRMED", "LIKELY_FALSE_POSITIVE"):
            raise ValueError("status must be CONFIRMED or LIKELY_FALSE_POSITIVE")
        if not any(i["incident_id"] == incident_id for i in CityEngine.get_incidents(self)):
            raise KeyError(incident_id)
        self.verification_decisions[incident_id] = {
            "status": status, "by": by, "note": note[:500],
            "at": datetime.now(timezone.utc).isoformat(),
        }
        continuity = self.get_continuity()
        self.monitoring.record_action(incident_id[:8], "VERIFY_" + status, {
            "executed": True, "reason": f"{by}: {note}" if note else by,
            "continuity_before": continuity, "continuity_after": continuity,
        })
        return self.get_verifications()[incident_id]

    def set_maintenance(self, asset_id, minutes, note, by):
        if self.registry.get_asset(asset_id) is None:
            raise ValueError("Unknown city asset")
        if minutes <= 0:
            self.maintenance_windows.pop(asset_id, None)
            return None
        until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
        self.maintenance_windows[asset_id] = {
            "until": until.isoformat(), "note": note[:200], "by": by,
        }
        return self.maintenance_windows[asset_id]

    def get_city_status(self):

        result = super().get_city_status()

        result["verifications"] = list(self.get_verifications().values())
        result["tasks"] = self.task_board.all()
        result["maintenance_windows"] = dict(self.maintenance_windows)

        result["continuity_history"] = (
            self.monitoring.get_continuity_history()
        )

        result["action_history"] = (
            self.monitoring.get_action_history()
        )

        return result
