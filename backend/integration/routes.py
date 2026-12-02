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
    raise HTTPException(
        status_code=409,
        detail="Approved response plan required"
    )
