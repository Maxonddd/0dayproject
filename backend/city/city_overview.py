"""
Macro (city-wide) view: what the mayor / emergency manager needs to see.

Rolls every system up by district and by service sector, estimates how many
residents are affected right now, and shows the data pipeline's volume and
throughput, together with how many alarms the false-alarm gate filtered out.
"""


def _state(engine, asset, unavailable):
    if asset.asset_id in unavailable:
        return "down"
    if asset.isolated or asset.backup_active or asset.risk_score >= 30:
        return "at_risk"
    return "healthy"


def _roll_up(engine, key, unavailable):
    groups = {}
    for asset in engine.registry.get_all_assets():
        name = getattr(asset, key)
        g = groups.setdefault(name, {
            "name": name, "systems": 0, "healthy": 0, "at_risk": 0, "down": 0,
            "residents_served": 0, "residents_affected": 0, "assets": [],
        })
        state = _state(engine, asset, unavailable)
        g["systems"] += 1
        g[state] += 1
        g["residents_served"] = max(g["residents_served"], asset.residents_served)
        if state == "down":
            g["residents_affected"] = max(g["residents_affected"], asset.residents_served)
        g["assets"].append({"asset_id": asset.asset_id, "name": asset.name, "state": state})
    for g in groups.values():
        g["status"] = "down" if g["down"] else "at_risk" if g["at_risk"] else "healthy"
    return sorted(groups.values(), key=lambda g: (-g["down"], -g["at_risk"], g["name"]))


def city_overview(engine, pipeline=None):
    continuity = engine.get_continuity()
    unavailable = set(continuity.get("unavailable_assets", []))
    verifications = engine.get_verifications()
    incidents = engine.get_incidents()
    open_incidents = [i for i in incidents if i.get("status") not in ("RESOLVED", "FALSE_POSITIVE")]
    by_status = {}
    for i in open_incidents:
        s = verifications.get(i["incident_id"], {}).get("status", "NEEDS_VERIFICATION")
        by_status[s] = by_status.get(s, 0) + 1
    filtered = sum(1 for v in verifications.values() if v["status"] in ("LIKELY_FALSE_POSITIVE", "FALSE_POSITIVE"))

    assets = engine.registry.get_all_assets()
    down = [a for a in assets if a.asset_id in unavailable]
    tasks = engine.task_board.all()

    ingest = None
    if pipeline is not None:
        ingest = pipeline.throughput()
    ingest = ingest or {}
    ingest["events"] = len(engine.correlator.events)

    return {
        "continuity_score": continuity.get("continuity_score"),
        "residents_total": max((a.residents_served for a in assets), default=0),
        "residents_affected": max((a.residents_served for a in down), default=0),
        "systems": {
            "total": len(assets),
            "down": len(down),
            "at_risk": sum(1 for a in assets if _state(engine, a, unavailable) == "at_risk"),
        },
        "districts": _roll_up(engine, "district", unavailable),
        "sectors": _roll_up(engine, "sector", unavailable),
        "incidents": {
            "open": len(open_incidents),
            "by_verification": by_status,
            "false_alarms_filtered": filtered,
            "total": len(incidents),
        },
        "field_tasks": {
            "open": sum(1 for t in tasks if t["status"] in ("NEW", "ACKNOWLEDGED")),
            "done": sum(1 for t in tasks if t["status"] == "DONE"),
        },
        "ingest": ingest,
    }
