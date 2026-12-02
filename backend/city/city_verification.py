"""
False-alarm gate: is this incident real before we act on it?

A city cannot isolate its water plant or its traffic center because one
sensor hiccupped. Before any containment, each incident is verified from
independent evidence and gets one of these states:

  CONFIRMED              enough independent evidence, or a person confirmed it
  NEEDS_VERIFICATION     not enough evidence yet: a field check is requested
  LIKELY_FALSE_POSITIVE  evidence points to a false alarm (planned maintenance,
                         the field technician found nothing, a single weak signal)
  FALSE_POSITIVE         closed as a false alarm

Containment (isolating a system) is only allowed for CONFIRMED incidents;
a SOC commander can override with a written reason, which is recorded.

Each check says what it looked at, so the operator sees *why*:

  independent signals    >= 2 different detectors/rules fired (logs, telemetry, ML)
  several systems        the incident spans >= 2 city systems (correlation)
  external address       traffic from/to an address outside the city network
  attacker technique     attack techniques (initial access, C2, lateral movement...)
  sustained              >= 3 events, or the activity lasts >= 10 seconds
  ML model agrees        the ML log classifier says attack
  service impact         the system really is down / degraded (health check)
  maintenance window     the system is in a planned maintenance window   (against)
  field report           what the technician found on site            (for/against)
"""

from datetime import datetime, timezone

from backend.city.city_incident_story import (
    ATTACK_PHASES,
    MALICIOUS_TYPES,
    _is_external,
    _ml,
    _parse,
    _ts,
)


# ML scenarios that are normal planned work, not incidents
ROUTINE_SCENARIOS = {"firmware_update", "backup_job", "server_maintenance_reboot"}

CONFIRM_AT = 60          # score at which an incident counts as confirmed
SUSPECT_BELOW = 25       # below this, with something against it -> likely false alarm

STATUS_TEXT = {
    "CONFIRMED": "Confirmed real",
    "NEEDS_VERIFICATION": "Needs verification",
    "LIKELY_FALSE_POSITIVE": "Likely false alarm",
    "FALSE_POSITIVE": "False alarm (closed)",
}


def _now():
    return datetime.now(timezone.utc)


def _maintenance_for(engine, asset_ids):
    """Active maintenance windows on any of these assets."""
    now = _now()
    out = []
    for asset_id in asset_ids:
        window = getattr(engine, "maintenance_windows", {}).get(asset_id)
        if window and _ts(window["until"]) > now:
            out.append({"asset_id": asset_id, **window})
    return out


def assess(engine, incident):
    """Verification of one incident (an item of engine.get_incidents())."""

    events = sorted((_parse(e) for e in incident["events"]), key=lambda e: e["time"])
    observed = incident["impact"]["observed_assets"]
    incident_id = incident["incident_id"]
    registry = engine.registry

    checks = []

    def check(key, label, passed, points, detail):
        checks.append({
            "key": key,
            "label": label,
            "passed": passed,          # True = supports "real", False = against, None = n/a
            "points": points if passed else 0,
            "detail": detail,
        })

    # independent signals
    signals = sorted({e["rule"] or e["event_type"] for e in events})
    check("independent_signals", "Independent signals", len(signals) >= 2, 20,
          f"{len(signals)} different detector(s): " + ", ".join(signals[:6]))

    # several systems
    check("several_systems", "Several systems involved", len(observed) >= 2, 15,
          f"{len(observed)} system(s): " + ", ".join(observed))

    # external address
    external = [e["source_ip"] for e in events if _is_external(e["source_ip"])] + \
               [e["destination_ip"] for e in events if _is_external(e["destination_ip"])]
    check("external_address", "External address involved", bool(external), 20,
          ("Traffic with " + ", ".join(dict.fromkeys(external))) if external else "Only city-internal addresses")

    # attacker technique
    techniques = [p for p in dict.fromkeys(e["phase"] for e in events) if p in ATTACK_PHASES]
    malicious = any(e["event_type"] in MALICIOUS_TYPES for e in events)
    check("attacker_technique", "Attacker techniques seen", bool(techniques or malicious), 20,
          ", ".join(techniques) if techniques else
          ("Unauthorized access / malicious activity" if malicious else "None"))

    # sustained
    span = (_ts(events[-1]["time"]) - _ts(events[0]["time"])).total_seconds() if len(events) > 1 else 0
    sustained = len(events) >= 3 or span >= 10
    check("sustained", "Sustained activity", sustained, 10,
          f"{len(events)} event(s) over {round(span)} s")

    # ML model
    ml = [_ml(e["rule"]) for e in events if _ml(e["rule"])]
    if ml:
        attack_votes = sum(1 for a, _ in ml if a)
        check("ml_agrees", "ML model agrees", attack_votes > 0, 15,
              f"ML says {'attack' if attack_votes else 'technical fault'} on {len(ml)} line(s)")
    else:
        checks.append({"key": "ml_agrees", "label": "ML model agrees", "passed": None,
                       "points": 0, "detail": "No ML verdict for these events"})

    # service impact (health)
    down = [a for a in observed
            if registry.get_asset(a) and registry.get_asset(a).operational_status != "ONLINE"]
    check("service_impact", "Service impact confirmed", bool(down), 10,
          ("Not working: " + ", ".join(down)) if down else "Every system still answers its health check")

    # planned / routine activity recognised by the ML model (against)
    # (only when every event of the incident is such routine work)
    routine = sorted({scenario.replace("_", " ") for is_attack, scenario in ml
                      if not is_attack and scenario in ROUTINE_SCENARIOS})
    all_routine = bool(events) and all(
        _ml(e["rule"]) and not _ml(e["rule"])[0] and _ml(e["rule"])[1] in ROUTINE_SCENARIOS for e in events)
    if routine and all_routine:
        checks.append({
            "key": "routine_activity", "label": "Routine / planned activity", "passed": False, "points": -40,
            "detail": "The ML model recognises this as routine work: " + ", ".join(routine),
        })

    # maintenance window (against)
    maintenance = _maintenance_for(engine, observed)
    if maintenance:
        checks.append({
            "key": "maintenance", "label": "Planned maintenance window", "passed": False, "points": -40,
            "detail": "; ".join(f"{m['asset_id']}: {m.get('note') or 'maintenance'} (until {m['until'][11:16]} UTC)"
                                for m in maintenance),
        })
    else:
        checks.append({"key": "maintenance", "label": "Planned maintenance window", "passed": None,
                       "points": 0, "detail": "No planned work on these systems"})

    # field report
    field = None
    board = getattr(engine, "task_board", None)
    if board is not None:
        reports = [t for t in board.for_incident(incident_id)
                   if t["kind"] == "VERIFY_ON_SITE" and t["status"] == "DONE"]
        if reports:
            field = reports[-1]
    if field and field["result"] == "ISSUE_FOUND":
        checks.append({"key": "field_report", "label": "Field check", "passed": True, "points": 40,
                       "detail": f"{field['completed_by']} found a real problem: {field['note'] or 'confirmed on site'}"})
    elif field and field["result"] == "ALL_CLEAR":
        checks.append({"key": "field_report", "label": "Field check", "passed": False, "points": -60,
                       "detail": f"{field['completed_by']} found nothing wrong on site: {field['note'] or 'all clear'}"})
    else:
        pending = board is not None and any(
            t["kind"] == "VERIFY_ON_SITE" and t["status"] in ("NEW", "ACKNOWLEDGED")
            for t in board.for_incident(incident_id))
        checks.append({"key": "field_report", "label": "Field check", "passed": None, "points": 0,
                       "detail": "Technician on the way" if pending else "Not requested"})

    score = max(0, min(100, sum(c["points"] for c in checks)))
    against = [c for c in checks if c["passed"] is False and c["points"] < 0]
    attack_evidence = bool(external) and bool(techniques or malicious)

    decision = getattr(engine, "verification_decisions", {}).get(incident_id)
    closure = incident.get("closure")

    if closure and closure.get("reason") == "FALSE_POSITIVE":
        status, why = "FALSE_POSITIVE", closure.get("label")
    elif decision:
        status = decision["status"]
        why = f"{decision['by']} marked it {STATUS_TEXT[status].lower()}" + (
            f": {decision['note']}" if decision.get("note") else "")
    elif field and field["result"] == "ISSUE_FOUND":
        status, why = "CONFIRMED", "The field technician confirmed the problem on site"
    elif field and field["result"] == "ALL_CLEAR" and not attack_evidence:
        status, why = "LIKELY_FALSE_POSITIVE", "The field technician found nothing wrong on site"
    elif against and not attack_evidence:
        status, why = "LIKELY_FALSE_POSITIVE", (
            "The system is in a planned maintenance window" if maintenance
            else "It looks like routine planned work, not an incident")
    elif score >= CONFIRM_AT:
        status, why = "CONFIRMED", "Enough independent evidence (score %d/100)" % score
    elif score < SUSPECT_BELOW and len(events) == 1 and not down:
        status, why = "LIKELY_FALSE_POSITIVE", "A single weak signal with nothing to back it up"
    else:
        status, why = "NEEDS_VERIFICATION", "Not enough evidence yet (score %d/100): check on site" % score

    # Once confirmed, an incident stays confirmed while it is handled (its
    # evidence fades as systems are restored), unless a person or the field
    # report says otherwise.
    first = getattr(engine, "first_confirmed", None)
    if (first is not None and incident_id in first and not decision and not field
            and status in ("NEEDS_VERIFICATION", "LIKELY_FALSE_POSITIVE")):
        status, why = "CONFIRMED", "Confirmed earlier from the evidence"

    if against and attack_evidence and status == "CONFIRMED" and not decision:
        why += " (attack seen during a maintenance window: treat as real)"

    # first time this incident counted as confirmed (time to verify)
    confirmed_at = None
    if first is not None:
        if status == "CONFIRMED" and incident_id not in first:
            first[incident_id] = _now().isoformat()
        confirmed_at = first.get(incident_id)

    return {
        "incident_id": incident_id,
        "status": status,
        "status_text": STATUS_TEXT[status],
        "why": why,
        "score": score,
        "confirm_at": CONFIRM_AT,
        "checks": checks,
        "decision": decision,
        "confirmed_at": confirmed_at,
        "can_act": status == "CONFIRMED",
        "next_step": {
            "CONFIRMED": "Act: isolate and recover in priority order",
            "NEEDS_VERIFICATION": "Send a field technician to check, or confirm it from more evidence",
            "LIKELY_FALSE_POSITIVE": "Do not isolate. Close as a false alarm once checked",
            "FALSE_POSITIVE": "Closed: nothing to do",
        }[status],
    }


def assess_all(engine):
    return {i["incident_id"]: assess(engine, i) for i in engine.get_incidents()}


def gate(engine, asset_id):
    """Open incidents on this asset that are not verified (blocking an action)."""
    blocking = []
    for incident in engine.get_incidents():
        if incident.get("status") in ("RESOLVED", "FALSE_POSITIVE"):
            continue
        if asset_id not in incident["impact"]["observed_assets"]:
            continue
        v = assess(engine, incident)
        if not v["can_act"]:
            blocking.append(v)
    return blocking


def gate_message(asset_id, blocking):
    v = blocking[0]
    return (f"{asset_id} is part of incident {v['incident_id'][:8]} which is "
            f"'{v['status_text']}' ({v['why']}). Verify it first, or override with a reason.")
