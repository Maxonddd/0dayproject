"""
/integration endpoints: one place to check that all groups are wired in.
"""

import os

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.auth.permissions import require_permission
from backend.auth.simulation_auth import require_simulation
from backend.city.city_event import CityEvent
from backend.city.city_routes import city, enforce_verification_gate, simulation_city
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
async def get_integration_status(analyst: dict = Depends(require_permission("city:view"))):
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
async def get_recovery_queue(mode: str = "simulation", analyst: dict = Depends(require_permission("city:view"))):
    """Ordered recovery plan from the active RecoveryPrioritizer (role 1)."""
    engine = engine_for(mode)
    return [item.model_dump() for item in plugins.recovery_prioritizer.prioritize(engine)]


@router.get("/health")
async def get_health(mode: str = "simulation", analyst: dict = Depends(require_permission("city:view"))):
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
async def reset_simulation(analyst: dict = Depends(require_permission("simulation:reset"))):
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
    # Act on incidents that are not verified yet (SOC commander only)
    override_reason: str = ""


def _execute_one(engine, item):
    """Contain first when the queue says so, then run the recovery steps."""

    asset = engine.registry.get_asset(item.asset_id)
    contained = None
    if item.stage != "CONTAINED" and item.recommendation in ("ACTIVATE_BACKUP_AND_ISOLATE", "ISOLATE_ASSET"):
        contained = engine.contain_asset(asset.asset_id, approved=True).get("action")
    return asset, contained


@router.post("/simulation/execute")
async def execute_recovery(request: ExecuteRequest, analyst: dict = Depends(require_permission("response:execute"))):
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
        # False-alarm gate: do not isolate / restore systems of an incident
        # that is not verified yet; the rest of the queue goes on.
        try:
            enforce_verification_gate(engine, item.asset_id, analyst, request.override_reason)
        except HTTPException as blocked:
            results.append({
                "asset_id": item.asset_id, "rank": item.rank, "recovered": False,
                "reason": "Not verified: " + blocked.detail, "execution": [],
                "gated": True,
            })
            if request.asset_id:
                break
            continue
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
async def get_incident_stories(mode: str = "simulation", analyst: dict = Depends(require_permission("city:view"))):
    """Every incident's story plus MTTD / MTTC / MTTR across incidents."""
    from backend.city.city_incident_story import average_metrics
    engine = engine_for(mode)
    stories = _stories(engine, mode)
    return {"metrics": average_metrics(stories), "stories": stories}


@router.get("/results")
async def get_results(mode: str = "simulation", analyst: dict = Depends(require_permission("city:view"))):
    """Service downtime (and downtime avoided on backup) plus detection accuracy."""
    from backend.city.city_incident_story import average_metrics
    from backend.city.city_results import results_summary
    engine = engine_for(mode)
    return {"metrics": average_metrics(_stories(engine, mode)), **results_summary(engine)}


@router.get("/incident-story/{incident_id}")
async def get_incident_story(incident_id: str, mode: str = "simulation", analyst: dict = Depends(require_permission("city:view"))):
    engine = engine_for(mode)
    for story in _stories(engine, mode):
        if story["incident_id"] == incident_id:
            return story
    raise HTTPException(status_code=404, detail="Unknown incident")


# ======================================================================
# False-alarm gate: verify an incident is real before acting on it
# ======================================================================

class VerifyRequest(BaseModel):
    status: str  # CONFIRMED or LIKELY_FALSE_POSITIVE
    note: str = ""


@router.get("/verifications")
async def get_verifications(mode: str = "simulation", user: dict = Depends(require_permission("city:view"))):
    """Per incident: confirmed / needs verification / likely false alarm, with the evidence."""
    return list(engine_for(mode).get_verifications().values())


@router.post("/incidents/{incident_id}/verify")
async def verify_incident(incident_id: str, request: VerifyRequest, mode: str = "simulation",
                          user: dict = Depends(require_permission("incident:verify"))):
    engine = engine_for(mode)
    try:
        return engine.decide_verification(incident_id, request.status, user["user_id"], request.note)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown incident")
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


class MaintenanceRequest(BaseModel):
    asset_id: str
    minutes: int = 60  # 0 ends the window
    note: str = ""


@router.post("/maintenance")
async def set_maintenance(request: MaintenanceRequest, mode: str = "simulation",
                          user: dict = Depends(require_permission("maintenance:manage"))):
    """Declare planned work on a system: alarms from it are treated as suspect."""
    engine = engine_for(mode)
    try:
        window = engine.set_maintenance(request.asset_id, min(request.minutes, 24 * 60), request.note, user["user_id"])
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return {"asset_id": request.asset_id, "maintenance": window}


# ======================================================================
# Field tasks: what the technician in the field has to do
# ======================================================================

class TaskRequest(BaseModel):
    incident_id: str
    asset_id: str
    kind: str = "VERIFY_ON_SITE"
    reason: str = ""
    assignee: str | None = None


class TaskResultRequest(BaseModel):
    result: str  # ISSUE_FOUND or ALL_CLEAR
    note: str = ""


class TaskAssignRequest(BaseModel):
    assignee: str | None = None


def _task_or_404(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown task")
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.get("/tasks")
async def get_tasks(mode: str = "simulation", user: dict = Depends(require_permission("tasks:view"))):
    engine = engine_for(mode)
    engine.get_verifications()  # creates the tasks the incidents call for
    tasks = engine.task_board.all()
    if user["role"] == "FIELD_TECH":
        tasks = [t for t in tasks if t["assignee"] in (None, user["user_id"])]
    return {"user_id": user["user_id"], "tasks": tasks}


@router.post("/tasks")
async def create_task(request: TaskRequest, mode: str = "simulation",
                      user: dict = Depends(require_permission("tasks:assign"))):
    engine = engine_for(mode)
    try:
        return engine.task_board.create(engine, request.incident_id, request.asset_id, request.kind,
                                        reason=request.reason, created_by=user["user_id"],
                                        assignee=request.assignee)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/tasks/{task_id}/assign")
async def assign_task(task_id: str, request: TaskAssignRequest, mode: str = "simulation",
                      user: dict = Depends(require_permission("tasks:assign"))):
    return _task_or_404(engine_for(mode).task_board.assign, task_id, request.assignee)


@router.post("/tasks/{task_id}/ack")
async def acknowledge_task(task_id: str, mode: str = "simulation",
                           user: dict = Depends(require_permission("tasks:work"))):
    return _task_or_404(engine_for(mode).task_board.acknowledge, task_id, user["user_id"])


@router.post("/tasks/{task_id}/complete")
async def complete_task(task_id: str, request: TaskResultRequest, mode: str = "simulation",
                        user: dict = Depends(require_permission("tasks:work"))):
    engine = engine_for(mode)
    task = _task_or_404(engine.task_board.complete, task_id, user["user_id"], request.result, request.note)
    # the report feeds straight back into the incident's verification
    verification = engine.get_verifications().get(task["incident_id"])
    return {"task": task, "verification": verification}


# ======================================================================
# Macro view: the whole city at a glance (districts, sectors, residents)
# ======================================================================

@router.get("/city-overview")
async def get_city_overview(mode: str = "simulation", user: dict = Depends(require_permission("city:view"))):
    from backend.city.city_overview import city_overview
    engine = engine_for(mode)
    pipeline = None
    if mode == "simulation":
        from backend.city.city_routes import simulation_logs
        pipeline = simulation_logs
    return city_overview(engine, pipeline)
