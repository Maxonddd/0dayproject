"""
/integration endpoints: one place to check that all groups are wired in.
"""

import os

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.auth.auth_routes import require_analyst
from backend.auth.simulation_auth import require_simulation
from backend.city.city_event import CityEvent
from backend.city.city_routes import city, simulation_city
from backend.integration.contracts import ALL_CONTRACTS, EventBatch
from backend.integration.plugins import apply_plugins, plugins


router = APIRouter(prefix="/integration", tags=["Integration"])


def simulation_enabled():
    return os.getenv("SIMULATION_ENABLED", "false").lower() == "true"


def engine_for(mode: str):
    if mode == "real":
        return city
    if mode == "simulation":
        if not simulation_enabled():
            raise HTTPException(status_code=403, detail="Simulation disabled")
        return simulation_city
    raise HTTPException(status_code=400, detail="mode must be 'real' or 'simulation'")


@router.get("/contracts")
async def get_contracts():
    """JSON Schema of every data format groups exchange (public, no secrets)."""
    return {name: model.model_json_schema() for name, model in ALL_CONTRACTS.items()}


@router.get("/status")
async def get_integration_status(analyst: dict = Depends(require_analyst)):
    """Which implementation is active in each plug-in slot, and engine sizes."""
    return {
        "plugins": plugins.describe(),
        "simulation_enabled": simulation_enabled(),
        "engines": {
            "real": {"assets": len(city.registry.assets), "events": len(city.correlator.events)},
            "simulation": {
                "assets": len(simulation_city.registry.assets),
                "events": len(simulation_city.correlator.events),
            },
        },
    }


@router.get("/recovery-queue")
async def get_recovery_queue(mode: str = "simulation", analyst: dict = Depends(require_analyst)):
    """Ordered recovery plan from the active RecoveryPrioritizer (role 1)."""
    engine = engine_for(mode)
    return [item.model_dump() for item in plugins.recovery_prioritizer.prioritize(engine)]


@router.get("/health")
async def get_health(mode: str = "simulation", analyst: dict = Depends(require_analyst)):
    """Per-asset health from the active HealthChecker (role 2)."""
    engine = engine_for(mode)
    return [item.model_dump() for item in plugins.health_checker.check(engine)]


@router.post("/simulation/events/batch")
async def ingest_simulated_batch(batch: EventBatch, simulation: bool = Depends(require_simulation)):
    """Bulk ingest for the data group / scenario files (simulation engine only)."""
    results = []
    for item in batch.events:
        try:
            if item.event_type:
                event = CityEvent(
                    asset_id=item.asset_id,
                    event_type=item.event_type,
                    source_ip=item.source_ip,
                    destination_ip=item.destination_ip,
                    details=item.details,
                    telemetry=item.telemetry,
                )
                result = simulation_city.process_event(event)
            else:
                result = simulation_city.process_telemetry(
                    asset_id=item.asset_id,
                    telemetry=item.telemetry,
                    source_ip=item.source_ip,
                    destination_ip=item.destination_ip,
                )
            ev = result["event"]
            results.append({
                "asset_id": item.asset_id,
                "accepted": True,
                "event_type": ev["event_type"],
                "risk_score": ev["risk_score"],
                "risk_level": ev["risk_level"],
                "incident_id": ev["incident_id"],
            })
        except ValueError as error:
            results.append({"asset_id": item.asset_id, "accepted": False, "error": str(error)})
    return {
        "accepted": sum(1 for r in results if r["accepted"]),
        "rejected": sum(1 for r in results if not r["accepted"]),
        "results": results,
        "continuity": simulation_city.get_continuity(),
    }


@router.post("/simulation/reset")
async def reset_simulation(analyst: dict = Depends(require_analyst)):
    """Put the simulated city back to its initial healthy state (for demos and tests)."""
    if not simulation_enabled():
        raise HTTPException(status_code=403, detail="Simulation disabled")
    # Re-initialise in place: other modules hold a reference to this object.
    simulation_city.__init__()
    apply_plugins(simulation_city)
    return {"reset": True, "continuity": simulation_city.get_continuity()}


# ======================================================================
# Recovery execution driven by the recovery queue (role 1 -> execution)
# ======================================================================

class ExecuteRequest(BaseModel):
    """Run Recovery Execution for one asset, or (asset_id omitted) for the
    whole queue in priority order. The analyst confirms the verification
    checks once for everything that is executed."""

    asset_id: str | None = None
    threat_removed: bool = False
    integrity_verified: bool = False
    health_check_passed: bool = False
    approved: bool = False


def _execute_one(engine, item):
    """Contain first when the queue says so, then run the recovery steps."""

    asset = engine.registry.get_asset(item.asset_id)
    contained = None
    if item.stage != "CONTAINED" and item.recommendation in ("ACTIVATE_BACKUP_AND_ISOLATE", "ISOLATE_ASSET"):
        contained = engine.contain_asset(asset.asset_id, approved=True).get("action")
    return asset, contained


@router.post("/simulation/execute")
async def execute_recovery(request: ExecuteRequest, analyst: dict = Depends(require_analyst)):
    engine = engine_for("simulation")
    checks = dict(
        threat_removed=request.threat_removed,
        integrity_verified=request.integrity_verified,
        health_check_passed=request.health_check_passed,
        approved=request.approved,
    )
    if not all(checks.values()):
        raise HTTPException(status_code=400, detail="All verification checks must be confirmed")

    start = engine.get_continuity()["continuity_score"]
    results = []
    attempted = set()

    for _ in range(len(engine.registry.assets) + 1):
        queue = plugins.recovery_prioritizer.prioritize(engine)
        if request.asset_id:
            candidates = [q for q in queue if q.asset_id == request.asset_id and q.asset_id not in attempted]
        else:
            candidates = [q for q in queue if not q.blocked_by and q.asset_id not in attempted]
        if not candidates:
            break
        item = candidates[0]
        attempted.add(item.asset_id)
        if item.blocked_by:
            results.append({
                "asset_id": item.asset_id, "rank": item.rank, "recovered": False,
                "reason": "Waiting for " + ", ".join(item.blocked_by), "execution": [],
            })
            break
        asset, contained = _execute_one(engine, item)
        outcome = engine.recover_asset(asset.asset_id, **checks)
        results.append({
            "asset_id": asset.asset_id,
            "name": asset.name,
            "rank": item.rank,
            "priority": item.priority,
            "contained_first": contained,
            "recovered": outcome.get("recovered", False),
            "reason": outcome.get("reason"),
            "execution": outcome.get("execution", []),
            "continuity_after": engine.get_continuity()["continuity_score"],
        })
        if request.asset_id:
            break

    return {
        "algorithm": plugins.recovery_prioritizer.name,
        "continuity_before": start,
        "continuity_after": engine.get_continuity()["continuity_score"],
        "results": results,
        "remaining": [q.asset_id for q in plugins.recovery_prioritizer.prioritize(engine)],
    }


# ======================================================================
# Incident story: the challenge questions answered per incident
# ======================================================================

def _stories(engine, mode):
    from backend.city.city_incident_story import build_story
    first_seen = {}
    if mode == "simulation":
        from backend.city.city_routes import simulation_logs
        simulation_logs._check_engine_reset()
        first_seen = dict(simulation_logs.first_seen_ip)
    queue = plugins.recovery_prioritizer.prioritize(engine)
    return [build_story(engine, i, queue, first_seen) for i in engine.get_incidents()]


@router.get("/incident-stories")
async def get_incident_stories(mode: str = "simulation", analyst: dict = Depends(require_analyst)):
    """Every incident's story plus MTTD / MTTC / MTTR across incidents."""
    from backend.city.city_incident_story import average_metrics
    engine = engine_for(mode)
    stories = _stories(engine, mode)
    return {"metrics": average_metrics(stories), "stories": stories}


@router.get("/incident-story/{incident_id}")
async def get_incident_story(incident_id: str, mode: str = "simulation", analyst: dict = Depends(require_analyst)):
    engine = engine_for(mode)
    for story in _stories(engine, mode):
        if story["incident_id"] == incident_id:
            return story
    raise HTTPException(status_code=404, detail="Unknown incident")
