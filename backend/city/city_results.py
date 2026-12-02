"""
Results: how well the city was protected, in the terms the challenge asks for.

* Service downtime: for every city system, how long it was really unavailable,
  how long it kept running on its backup instead (downtime avoided), and how
  many residents were without the service (resident-minutes). Computed from the
  continuity history, which is recorded on every event, isolation, recovery and
  incident closure.
* Accuracy: the ML model's measured holdout accuracy (backend/ml/model_card.json)
  plus what the false-alarm gate did live: incidents confirmed as real, false
  alarms stopped before anything was isolated, incidents still being verified.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

MODEL_CARD = Path(__file__).resolve().parents[1] / "ml" / "model_card.json"
FALSE_ALARM = ("LIKELY_FALSE_POSITIVE", "FALSE_POSITIVE")


def _ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def service_downtime(engine, now=None):
    now = now or datetime.now(timezone.utc)
    history = engine.monitoring.get_continuity_history()
    down, backup = {}, {}
    for i, record in enumerate(history):
        start = _ts(record["timestamp"])
        end = _ts(history[i + 1]["timestamp"]) if i + 1 < len(history) else now
        seconds = max(0.0, (end - start).total_seconds())
        for asset_id in record.get("unavailable_assets", []):
            down[asset_id] = down.get(asset_id, 0.0) + seconds
        for asset_id in record.get("backup_assets", []):
            backup[asset_id] = backup.get(asset_id, 0.0) + seconds

    current = history[-1] if history else {}
    rows = []
    for asset in engine.registry.get_all_assets():
        d, b = down.get(asset.asset_id, 0.0), backup.get(asset.asset_id, 0.0)
        if not d and not b:
            continue
        rows.append({
            "asset_id": asset.asset_id,
            "name": asset.name,
            "sector": getattr(asset, "sector", ""),
            "residents_served": asset.residents_served,
            "down_seconds": round(d, 1),
            "backup_seconds": round(b, 1),
            "resident_minutes": round(asset.residents_served * d / 60),
            "down_now": asset.asset_id in current.get("unavailable_assets", []),
        })
    rows.sort(key=lambda r: (-r["resident_minutes"], -r["down_seconds"]))

    scores = [r["continuity_score"] for r in history]
    lowest = min(scores) if scores else None
    restored_at = None
    if lowest is not None and lowest < 100 and history[-1]["continuity_score"] >= 100:
        restored_at = next(
            (r["timestamp"] for r in reversed(history) if r["continuity_score"] < 100), None)
        if restored_at:
            idx = [r["timestamp"] for r in history].index(restored_at)
            restored_at = history[idx + 1]["timestamp"] if idx + 1 < len(history) else None

    return {
        "systems": rows,
        "total_down_seconds": round(sum(r["down_seconds"] for r in rows), 1),
        "total_backup_seconds": round(sum(r["backup_seconds"] for r in rows), 1),
        "resident_minutes": sum(r["resident_minutes"] for r in rows),
        "lowest_continuity": lowest,
        "continuity_now": scores[-1] if scores else None,
        "restored_at": restored_at,
    }


def accuracy(engine):
    try:
        card = json.loads(MODEL_CARD.read_text())
    except (OSError, ValueError):
        card = None

    verifications = engine.get_verifications()
    incidents = {i["incident_id"]: i for i in engine.get_incidents()}
    contained = {
        a["asset_id"] for a in engine.monitoring.action_history
        if a["action"] == "CONTAIN" and a["success"]
    }
    confirmed = needs = stopped = isolated_anyway = 0
    for incident_id, v in verifications.items():
        status = v.get("status")
        if status == "CONFIRMED":
            confirmed += 1
        elif status in FALSE_ALARM:
            assets = set(incidents.get(incident_id, {}).get("impact", {}).get("observed_assets", []))
            if assets & contained:
                isolated_anyway += 1
            else:
                stopped += 1
        else:
            needs += 1
    return {
        "model": card,
        "gate": {
            "incidents": len(verifications),
            "confirmed": confirmed,
            "needs_verification": needs,
            "false_alarms_stopped": stopped,
            "false_alarms_isolated": isolated_anyway,
        },
    }


def results_summary(engine):
    return {"downtime": service_downtime(engine), "accuracy": accuracy(engine)}
