"""
Incident story: one answer sheet per incident for the analyst and the demo.

Answers the challenge questions from the incident's own evidence:
  * is it an attack or a fault?
  * where did it come from (attacker / C2 addresses, entry point)?
  * which assets are affected, and which are at risk through dependencies?
  * how did it move (lateral movement / attack path)?
  * what should be isolated or blocked?
  * how to restore safely, in which order?
plus the Detect -> Assess -> Contain -> Recover stages and the success
metrics (time to detect / assess / contain / recover).

Works with any event source. Events from the log pipeline carry
"[RULE] title | MITRE ... | evidence: ..." in their details, which gives
the richest story; plain events (city_attack_simulator.py) still work.
"""

import ipaddress
import re
from datetime import datetime

from backend.city.city_log_pipeline import IPS


DETAILS_RE = re.compile(
    r"^\[(?P<rule>[A-Z0-9\-]+)\]\s(?P<title>.*?)"
    r"(?:\s\|\sMITRE\s(?P<mitre>.*?))?"
    r"(?:\s\|\sevidence:\s(?P<evidence>.*))?$"
)

# Kill-chain phase per detection rule (log pipeline)
RULE_PHASE = {
    "SF-WEB-001": "Reconnaissance",
    "SF-AUTH-001": "Initial access",
    "SF-AUTH-002": "Initial access",
    "SF-WEB-002": "Execution",
    "SF-HOST-001": "Persistence",
    "SF-C2-001": "Command and control",
    "SF-LAT-001": "Discovery",
    "SF-LAT-002": "Lateral movement",
    "SF-CAM-003": "Lateral movement",
    "SF-TRF-001": "Impact",
    "SF-TRF-002": "Impact",
    "SF-CAM-001": "Impact",
    "SF-CAM-002": "Impact",
    "SF-ICS-001": "Impact",
    "SF-ICS-002": "Impact",
    "SF-ICS-003": "Impact",
    "SF-CAM-004": "Initial access",
    "SF-LAT-003": "Lateral movement",
    "SF-HOST-002": "Execution",
    "SF-PWR-001": "Impact",
    "SF-PWR-002": "Impact",
    "SF-PWR-003": "Impact",
    "SF-CAM-005": "Impact",
    "SF-IOT-001": "Fault",
    "SF-IOT-002": "Fault",
}

# Fallback for events without a rule (event type -> phase)
TYPE_PHASE = {
    "UNUSUAL_CONNECTION": "Initial access",
    "UNAUTHORIZED_ACCESS": "Initial access",
    "MALICIOUS_ACTIVITY": "Execution",
    "TELEMETRY_ANOMALY": "Impact",
    "INVALID_SIGNAL_STATE": "Impact",
    "VIDEO_STREAM_LOST": "Impact",
    "SERVICE_TIMEOUT": "Fault",
}

ATTACK_PHASES = {
    "Reconnaissance", "Initial access", "Execution", "Persistence",
    "Command and control", "Discovery", "Lateral movement",
}
MALICIOUS_TYPES = {"MALICIOUS_ACTIVITY", "UNAUTHORIZED_ACCESS"}

# What has to be checked before an asset is put back, by rule
RESTORE_NOTES = {
    "SF-WEB-002": "Remove the web shell from /uploads and redeploy the portal from a clean image",
    "SF-HOST-001": "Remove the attacker's cron job / dropped files, rotate service passwords",
    "SF-AUTH-002": "Reset the compromised account password and its sessions",
    "SF-C2-001": "Keep the C2 address blocked at the firewall before reconnecting",
    "SF-LAT-002": "Reset the admin account used for lateral movement",
    "SF-CAM-003": "Reset the VMS admin password",
    "SF-TRF-001": "Reload the signed signal timing plan, change the SNMP community",
    "SF-TRF-002": "Clear flash mode only after a field check of the junction",
    "SF-CAM-001": "Re-enable recording and verify the VMS configuration against the baseline",
    "SF-CAM-002": "Confirm every camera stream is back",
    "SF-ICS-001": "Restore PLC registers from the last known-good backup",
    "SF-ICS-002": "Bring the chlorine setpoint back to the safe range and verify with a manual sample",
    "SF-ICS-003": "Confirm the HMI watchdog sees the PLC again",
    "SF-IOT-001": "Replace or recharge the sensor, then confirm readings",
    "SF-CAM-004": "Change the camera's default admin password and update its firmware",
    "SF-LAT-003": "Block camera-to-server traffic at the firewall (camera VLAN)",
    "SF-HOST-002": "Remove the control tools and the attacker's account from the server",
    "SF-PWR-001": "Lock the RTU to the SCADA master only, then close the breaker from the control room",
    "SF-PWR-002": "Re-energize the feeder in steps after a field check",
    "SF-PWR-003": "Confirm power is back before restarting the device",
    "SF-CAM-005": "Confirm the camera stream is back after power returns",
}

# Events replayed by simulator/ml_replay.py carry rule MLA-<SCENARIO> (the ML
# model says attack) or MLF-<SCENARIO> (the ML model says fault / anomaly).
ML_C2_SCENARIOS = {"iot_botnet", "server_c2_exfil", "low_and_slow_exfil"}
ML_RESTORE = {
    "iot_botnet": "Re-flash the infected cameras/sensors, change default passwords, block the C2 domains",
    "server_c2_exfil": "Rebuild the server from a clean image and keep the C2 address blocked",
    "low_and_slow_exfil": "Block the exfiltration destination and DNS tunnel, rotate the database credentials",
    "ransomware_server": "Restore from the offline backup, reset the admin accounts, patch before reconnecting",
    "ddos_portal": "Keep upstream DDoS filtering on until traffic is back to baseline",
    "recon_scan": "Block the scanning address at the firewall and review exposed services",
    "false_data_injection": "Verify sensor readings against a manual measurement before trusting the PLC",
    "scada_pump_manipulation": "Restore the pump setpoints from the signed configuration, allow writes only from the SCADA master",
    "substation_breaker_attack": "Lock the RTU to the SCADA master, then close the breaker from the control room",
    "traffic_light_tamper": "Reload the signed timing plan and block remote configuration from outside",
    "pipe_burst": "Isolate the burst section, repair, then restore pressure gradually",
    "power_outage": "Restore power, then bring dependent systems back in order",
    "heatwave_load": "Shed non-critical load, then return to normal load in steps",
    "sensor_drift": "Recalibrate the sensor and confirm against a reference reading",
    "sensor_stuck": "Restart or replace the sensor, then confirm live readings",
    "sensor_dropout": "Check the field link and the device power, then confirm polling",
    "firmware_update": "Confirm the firmware version is the approved one",
    "backup_job": "No action: scheduled backup traffic",
    "server_maintenance_reboot": "Confirm the services came back after the planned reboot",
    "traffic_accident": "Coordinate with the police, then return the junction to its normal plan",
}


def _ml(rule):
    """(is_attack, scenario) for an ML rule, else None."""
    if rule and rule[:4] in ("MLA-", "MLF-"):
        return rule.startswith("MLA-"), rule[4:].lower().replace("-", "_")
    return None


QUOTED_USER = re.compile(r"'([^']+)'")


def _ts(value):
    return datetime.fromisoformat(value) if isinstance(value, str) else value


def _seconds(later, earlier):
    if later is None or earlier is None:
        return None
    return round(max(0.0, (later - earlier).total_seconds()), 1)


INTERNAL_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")]


def _is_external(ip):
    """Outside the city network. (Documentation ranges such as 203.0.113.x,
    used by the simulators for the attacker, count as external.)"""
    try:
        addr = ipaddress.ip_address(ip)
    except (TypeError, ValueError):
        return False
    return ip not in IPS and not any(addr in net for net in INTERNAL_NETS)


def _parse(event):
    m = DETAILS_RE.match(event.get("details") or "")
    rule = m.group("rule") if m else None
    title = (m.group("title") if m else None) or event.get("details") or event["event_type"]
    ml = _ml(rule)
    if ml and not ml[0]:
        phase = "Fault"
    elif ml and ml[1] in ML_C2_SCENARIOS:
        phase = "Command and control"
    elif ml and ml[1] == "recon_scan":
        phase = "Reconnaissance"
    else:
        phase = RULE_PHASE.get(rule) or TYPE_PHASE.get(event["event_type"], "Impact")
    return {
        "time": event["timestamp"],
        "asset_id": event["asset_id"],
        "event_type": event["event_type"],
        "risk_score": event["risk_score"],
        "risk_level": event["risk_level"],
        "source_ip": event.get("source_ip"),
        "destination_ip": event.get("destination_ip"),
        "rule": rule,
        "title": title,
        "mitre": m.group("mitre") if m else None,
        "evidence": m.group("evidence") if m else None,
        "phase": phase,
    }


def _node(ip_or_asset):
    """An IP from the city inventory becomes its asset id."""
    return IPS.get(ip_or_asset, ip_or_asset)


def build_story(engine, incident, queue, first_seen_ip=None):
    """`incident` is one item of engine.get_incidents(); `queue` is the active
    prioritizer's output (list of RecoveryQueueItem)."""

    first_seen_ip = first_seen_ip or {}
    registry = engine.registry
    events = sorted((_parse(e) for e in incident["events"]), key=lambda e: e["time"])
    observed = incident["impact"]["observed_assets"]
    name = lambda a: (registry.get_asset(a).name if registry.get_asset(a) else a)

    # ---------- attack or fault ----------
    phases = {e["phase"] for e in events}
    external_src = [e["source_ip"] for e in events if _is_external(e["source_ip"])]
    external_dst = [e["destination_ip"] for e in events if _is_external(e["destination_ip"])]
    reasons = []
    if phases & ATTACK_PHASES:
        reasons.append("Attack techniques seen: " + ", ".join(p for p in [
            "Reconnaissance", "Initial access", "Execution", "Persistence",
            "Command and control", "Discovery", "Lateral movement"] if p in phases))
    if external_src:
        reasons.append(f"Activity from an external address ({external_src[0]})")
    if external_dst:
        reasons.append(f"Outbound traffic to an external server ({external_dst[0]})")
    if any(e["event_type"] in MALICIOUS_TYPES for e in events):
        reasons.append("Unauthorized access or malicious activity detected")
    lateral_hops = [e for e in events if e["phase"] == "Lateral movement"]
    if lateral_hops:
        reasons.append(f"Moved between {len({e['asset_id'] for e in lateral_hops}) + 1} city systems")

    ml_events = [(e, _ml(e["rule"])) for e in events if _ml(e["rule"])]
    ml_reason = None
    if ml_events:
        attack_lines = [e for e, (a, _) in ml_events if a]
        picked = attack_lines or [e for e, _ in ml_events]
        scenarios = list(dict.fromkeys(_ml(e["rule"])[1].replace("_", " ") for e in picked))
        ml_reason = (f"ML model: {'attack' if attack_lines else 'technical fault'} "
                     f"({', '.join(scenarios)}) on {len(picked)} log lines")

    is_attack = bool(reasons)
    if not is_attack:
        reasons = [
            "No external address and no attacker techniques",
            "Looks like equipment failure: " + ", ".join(sorted({(_ml(e["rule"])[1].replace("_", " ") if _ml(e["rule"]) else e["title"]) for e in events}))[:200],
        ]
    if ml_reason:
        reasons.insert(0, ml_reason)
    confidence = (
        "high" if is_attack and (len(reasons) >= 3) else
        "medium" if is_attack else
        "high" if all(e["phase"] == "Fault" for e in events) else "medium"
    )

    # ---------- source ----------
    attackers = list(dict.fromkeys(external_src))
    c2 = list(dict.fromkeys(external_dst))
    entry = next((e for e in events if _is_external(e["source_ip"])), events[0] if events else None)
    source = {
        "attacker_ips": attackers,
        "c2_ips": c2,
        "entry_asset": entry["asset_id"] if entry else None,
        "entry_asset_name": name(entry["asset_id"]) if entry else None,
        "entry_technique": entry["title"] if entry else None,
        "accounts_used": sorted({
            u for e in events
            if e["rule"] in ("SF-AUTH-002", "SF-LAT-002", "SF-CAM-004") for u in QUOTED_USER.findall(e["title"])
        }),
    }

    # ---------- attack path ----------
    hops = []
    seen = set()
    for e in events:
        src = e["source_ip"]
        if not src:
            continue
        frm = _node(src)
        to = e["asset_id"]
        if frm == to:
            continue
        key = (frm, to)
        if key in seen:
            continue
        seen.add(key)
        hops.append({
            "from": frm,
            "from_external": _is_external(src),
            "to": to,
            "time": e["time"],
            "technique": e["title"],
            "rule": e["rule"],
            "mitre": e["mitre"],
            "lateral": not _is_external(src) and frm in observed,
        })
    for e in events:
        if _is_external(e["destination_ip"]) and (e["asset_id"], e["destination_ip"]) not in seen:
            seen.add((e["asset_id"], e["destination_ip"]))
            hops.append({
                "from": e["asset_id"], "from_external": False, "to": e["destination_ip"],
                "time": e["time"], "technique": e["title"], "rule": e["rule"],
                "mitre": e["mitre"], "lateral": False, "c2": True,
            })

    # ---------- affected ----------
    affected = []
    for asset_id in observed:
        asset = registry.get_asset(asset_id)
        mine = [e for e in events if e["asset_id"] == asset_id]
        affected.append({
            "asset_id": asset_id,
            "name": name(asset_id),
            "type": asset.asset_type if asset else None,
            "peak_risk": max((e["risk_score"] for e in mine), default=0),
            "phases": list(dict.fromkeys(e["phase"] for e in mine)),
            "status": asset.operational_status if asset else None,
            "isolated": bool(asset and asset.isolated),
        })
    at_risk = [
        {"asset_id": a, "name": name(a)}
        for a in incident["impact"].get("potentially_affected_assets", [])
    ]

    # ---------- isolate ----------
    isolate = []
    for item in affected:
        asset = registry.get_asset(item["asset_id"])
        action = engine.containment_engine.recommend_action(item["asset_id"])
        compromised = item["peak_risk"] >= 70 or any(
            p in ("Execution", "Persistence", "Lateral movement", "Command and control")
            for p in item["phases"]
        )
        isolate.append({
            "asset_id": item["asset_id"],
            "name": item["name"],
            "action": action,
            "needed": compromised and not item["isolated"],
            "done": item["isolated"] or (asset is not None and asset.security_status == "RECOVERED"),
            "reason": ", ".join(item["phases"]),
        })
    block = [{"ip": ip, "why": "attacker"} for ip in attackers] + [{"ip": ip, "why": "command and control"} for ip in c2]

    # ---------- restore ----------
    rank = {q.asset_id: q for q in queue}
    restore = []
    for asset_id in sorted(observed, key=lambda a: rank[a].rank if a in rank else 999):
        asset = registry.get_asset(asset_id)
        rules = [e["rule"] for e in events if e["asset_id"] == asset_id and e["rule"]]
        q = rank.get(asset_id)
        restore.append({
            "asset_id": asset_id,
            "name": name(asset_id),
            "rank": q.rank if q else None,
            "blocked_by": q.blocked_by if q else [],
            "done": asset is not None and asset.security_status == "RECOVERED" and not asset.isolated,
            "safety": list(dict.fromkeys(
                [RESTORE_NOTES[r] for r in rules if r in RESTORE_NOTES]
                + [ML_RESTORE[_ml(r)[1]] for r in rules if _ml(r) and _ml(r)[1] in ML_RESTORE])) or [
                "Verify the threat is removed and the configuration is intact, then run a health check"
            ],
            "steps": [
                s["label"] for s in engine.recovery_engine.plan_execution(asset)
                if s["required"] and (is_attack or s["key"] != "restore_from_backup")
            ] if asset else [],
        })

    # ---------- stages and metrics ----------
    first_event = _ts(events[0]["time"]) if events else None
    seen_times = [_ts(first_seen_ip[ip]) for ip in attackers if ip in first_seen_ip]
    started = min([t for t in seen_times + [first_event] if t is not None], default=None)
    detected = first_event
    high = next((e for e in events if e["risk_score"] >= 70), None)
    assessed = _ts(high["time"]) if high else first_event

    assets = set(observed)
    actions = engine.monitoring.get_action_history() if hasattr(engine, "monitoring") else []
    contained = next((
        _ts(a["timestamp"]) for a in actions
        if a["action"] == "CONTAIN" and a["success"] and a["asset_id"] in assets
        and started and _ts(a["timestamp"]) >= started
    ), None)

    closure = incident.get("closure")
    recovered = None
    if incident.get("status") in ("RESOLVED", "FALSE_POSITIVE"):
        if closure:
            recovered = _ts(closure["closed_at"])
        else:
            times = [
                _ts(r["timestamp"]) for r in engine.get_recovery_records()
                if r.get("recovered") and r["asset_id"] in assets
            ]
            recovered = max(times) if times else None
    if contained is None and recovered is not None:
        contained = None  # closed without a containment step

    stage = "RECOVER" if recovered else "CONTAIN" if contained else "ASSESS" if assessed else "DETECT"

    return {
        "incident_id": incident["incident_id"],
        "status": incident.get("status"),
        "closure": closure,
        "verdict": {
            "type": "ATTACK" if is_attack else "FAULT",
            "confidence": confidence,
            "reasons": reasons,
        },
        "source": source,
        "affected": affected,
        "at_risk": at_risk,
        "attack_path": hops,
        "kill_chain": events,
        "isolate": isolate,
        "block": block,
        "restore": restore,
        "stage": stage,
        "times": {
            "started": started.isoformat() if started else None,
            "detected": detected.isoformat() if detected else None,
            "assessed": assessed.isoformat() if assessed else None,
            "contained": contained.isoformat() if contained else None,
            "recovered": recovered.isoformat() if recovered else None,
        },
        "metrics": {
            "time_to_detect": _seconds(detected, started),
            "time_to_assess": _seconds(assessed, detected),
            "time_to_contain": _seconds(contained, detected),
            "time_to_recover": _seconds(recovered, detected),
        },
        "impact": incident["impact"],
    }


def average_metrics(stories):
    out = {}
    for key, label in (("time_to_detect", "mttd"), ("time_to_contain", "mttc"), ("time_to_recover", "mttr")):
        values = [s["metrics"][key] for s in stories if s["metrics"][key] is not None]
        out[label] = round(sum(values) / len(values), 1) if values else None
        out[label + "_count"] = len(values)
    return out
