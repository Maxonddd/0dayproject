"""
Field tasks: tell the people in the field what to do.

The SOC sees an incident on a screen; somebody has to drive to the junction,
look at the camera, or take a water sample. The task board turns each
incident into concrete, step-by-step tasks for a field technician, and the
technician's report flows back into the incident:

  VERIFY_ON_SITE     before acting: is the problem real? (feeds the false-alarm gate)
  REPAIR_ON_SITE     the incident is real and the system is down: fix it on site
  CONFIRM_RESTORED   after recovery: confirm the service really works again

Tasks are created automatically from the incidents (sync), or by an operator.
Results: ISSUE_FOUND / ALL_CLEAR.
"""

from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4


KIND_TEXT = {
    "VERIFY_ON_SITE": "Check on site: is it real?",
    "REPAIR_ON_SITE": "Repair on site",
    "CONFIRM_RESTORED": "Confirm the service is back",
}

# What to physically check, by system type
VERIFY_STEPS = {
    "CCTV": [
        "Look at the camera: is it physically there, undamaged, pointing at the junction?",
        "Check the power LED and the network cable in the pole cabinet",
        "Call the SOC and ask them to open the live stream while you watch the camera",
    ],
    "TRAFFIC": [
        "Watch the junction for two full light cycles: are the signals following the normal plan?",
        "Open the controller cabinet: any sign of tampering, unknown devices or open ports?",
        "Read the controller display: mode (normal / flash) and the active timing plan",
    ],
    "IOT": [
        "Check the sensor's power (battery level / mains) and its antenna",
        "Compare its reading with the handheld reference meter",
        "Look for physical damage or anything connected to the device that should not be there",
    ],
    "WATER": [
        "Take a manual chlorine / pressure sample and compare with the SCADA reading",
        "Check the PLC panel: run mode, alarms on the HMI, any laptop connected",
        "Confirm with the plant operator whether anyone changed setpoints today",
    ],
    "POWER": [
        "Check the breaker position and the protection relay alarms at the substation",
        "Confirm with the grid operator whether the switching was planned",
        "Look at the RTU cabinet for unknown devices or open doors",
    ],
    "MUNICIPAL_IT": [
        "Check the server's console in the data center: is it up, any ransom note or unknown processes?",
        "Confirm with IT whether planned work (patches, reboots, backups) is running now",
        "Note the time and anything unusual on the screen",
    ],
}

REPAIR_STEPS = {
    "CCTV": ["Reconnect / replace power and network for the camera", "Reset the camera's admin password and update firmware",
             "Confirm the live stream with the SOC"],
    "TRAFFIC": ["Switch the junction to the safe fixed plan by hand if needed", "Reload the signed timing plan on the controller",
                "Confirm normal operation for two light cycles"],
    "IOT": ["Replace or recharge the sensor", "Reconnect it to the gateway", "Confirm live readings with the SOC"],
    "WATER": ["Bring setpoints back to the safe range by hand", "Restore PLC values from the known-good backup with the plant engineer",
              "Take a manual sample to confirm"],
    "POWER": ["Re-energize the feeder in steps after the field check", "Lock the RTU to the SCADA master only",
              "Confirm voltage on the dependent feeders"],
    "MUNICIPAL_IT": ["Rebuild / restore the server from a clean backup with IT", "Reconnect it to the network only after the SOC approves",
                     "Confirm the dependent services start"],
}

CONFIRM_STEPS = {
    "CCTV": ["Watch the live stream with the SOC on the phone", "Confirm recording is on"],
    "TRAFFIC": ["Watch two full light cycles", "Confirm the controller shows the normal plan"],
    "IOT": ["Confirm the reading matches the reference meter"],
    "WATER": ["Take a manual sample: chlorine and pressure in the safe range"],
    "POWER": ["Confirm the breaker is closed and the feeders have voltage"],
    "MUNICIPAL_IT": ["Confirm the dependent city services answer"],
}


def _now():
    return datetime.now(timezone.utc).isoformat()


class TaskBoard:

    def __init__(self):
        self.lock = RLock()
        self.tasks = {}          # task_id -> task

    # ------------------------------------------------------------------

    def all(self):
        with self.lock:
            return sorted(self.tasks.values(), key=lambda t: (t["status"] == "DONE", t["status"] == "CANCELLED",
                                                              t["priority"], t["created_at"]))

    def for_incident(self, incident_id):
        with self.lock:
            return sorted((t for t in self.tasks.values() if t["incident_id"] == incident_id),
                          key=lambda t: t["created_at"])

    def get(self, task_id):
        return self.tasks.get(task_id)

    def _exists(self, incident_id, asset_id, kind):
        return any(t["incident_id"] == incident_id and t["asset_id"] == asset_id and t["kind"] == kind
                   for t in self.tasks.values())

    def create(self, engine, incident_id, asset_id, kind, reason="", created_by="SentinelFlow", assignee=None):
        asset = engine.registry.get_asset(asset_id)
        if asset is None:
            raise ValueError("Unknown city asset")
        if kind not in KIND_TEXT:
            raise ValueError("Unknown task kind")
        steps = {"VERIFY_ON_SITE": VERIFY_STEPS, "REPAIR_ON_SITE": REPAIR_STEPS,
                 "CONFIRM_RESTORED": CONFIRM_STEPS}[kind].get(asset.asset_type, ["Check the system on site"])
        priority = 1 if asset.criticality >= 5 else 2 if asset.criticality >= 4 else 3
        task = {
            "task_id": "T-" + uuid4().hex[:6].upper(),
            "incident_id": incident_id,
            "asset_id": asset_id,
            "asset_name": asset.name,
            "asset_type": asset.asset_type,
            "district": asset.district,
            "location": asset.location,
            "kind": kind,
            "title": f"{KIND_TEXT[kind]}: {asset.name}",
            "reason": reason,
            "steps": steps,
            "priority": priority,
            "assigned_role": "FIELD_TECH",
            "assignee": assignee,
            "status": "NEW",
            "result": None,
            "note": "",
            "created_by": created_by,
            "created_at": _now(),
            "acknowledged_at": None,
            "acknowledged_by": None,
            "completed_at": None,
            "completed_by": None,
        }
        with self.lock:
            self.tasks[task["task_id"]] = task
        return task

    def acknowledge(self, task_id, user_id):
        with self.lock:
            task = self.tasks.get(task_id)
            if task is None:
                raise KeyError(task_id)
            if task["status"] != "NEW":
                raise ValueError(f"Task is already {task['status'].lower()}")
            task.update(status="ACKNOWLEDGED", acknowledged_at=_now(), acknowledged_by=user_id,
                        assignee=task["assignee"] or user_id)
            return task

    def complete(self, task_id, user_id, result, note=""):
        if result not in ("ISSUE_FOUND", "ALL_CLEAR"):
            raise ValueError("result must be ISSUE_FOUND or ALL_CLEAR")
        with self.lock:
            task = self.tasks.get(task_id)
            if task is None:
                raise KeyError(task_id)
            if task["status"] in ("DONE", "CANCELLED"):
                raise ValueError(f"Task is already {task['status'].lower()}")
            if task["acknowledged_at"] is None:
                task.update(acknowledged_at=_now(), acknowledged_by=user_id)
            task.update(status="DONE", result=result, note=note[:500], completed_at=_now(),
                        completed_by=user_id, assignee=task["assignee"] or user_id)
            return task

    def assign(self, task_id, assignee):
        with self.lock:
            task = self.tasks.get(task_id)
            if task is None:
                raise KeyError(task_id)
            task["assignee"] = assignee or None
            return task

    # ------------------------------------------------------------------
    # automatic tasks from the incidents
    # ------------------------------------------------------------------

    def sync(self, engine, verifications):
        """Create the tasks the current incidents call for (idempotent)."""
        with self.lock:
            for incident in engine.get_incidents():
                iid = incident["incident_id"]
                v = verifications.get(iid)
                closed = incident.get("status") in ("RESOLVED", "FALSE_POSITIVE") and "closure" in incident
                observed = incident["impact"]["observed_assets"]

                if closed or (v and v["status"] == "FALSE_POSITIVE"):
                    for t in self.for_incident(iid):
                        if t["status"] == "NEW" and t["kind"] != "CONFIRM_RESTORED":
                            t.update(status="CANCELLED", note="Incident closed before the task started")
                    continue

                if v is None:
                    continue

                # 1. not verified: send someone to look at the most affected system
                if v["status"] in ("NEEDS_VERIFICATION", "LIKELY_FALSE_POSITIVE"):
                    primary = max(observed, key=lambda a: engine.registry.get_asset(a).risk_score)
                    if not any(t["kind"] == "VERIFY_ON_SITE" for t in self.for_incident(iid)):
                        self.create(engine, iid, primary, "VERIFY_ON_SITE",
                                    reason=f"{v['status_text']}: {v['why']}")
                    continue

                # 2. confirmed: repair what is down, confirm what came back
                for asset_id in observed:
                    asset = engine.registry.get_asset(asset_id)
                    if asset is None:
                        continue
                    if asset.operational_status == "OFFLINE" and not self._exists(iid, asset_id, "REPAIR_ON_SITE"):
                        self.create(engine, iid, asset_id, "REPAIR_ON_SITE",
                                    reason="The system is down and the incident is confirmed")
                    if (asset.security_status == "RECOVERED" and not asset.isolated
                            and not self._exists(iid, asset_id, "CONFIRM_RESTORED")):
                        self.create(engine, iid, asset_id, "CONFIRM_RESTORED",
                                    reason="Recovered by the SOC: confirm it really works on site")
                        # the repair is no longer needed once the SOC restored it
                        for t in self.for_incident(iid):
                            if t["asset_id"] == asset_id and t["kind"] == "REPAIR_ON_SITE" and t["status"] == "NEW":
                                t.update(status="CANCELLED", note="Restored remotely by the SOC")
