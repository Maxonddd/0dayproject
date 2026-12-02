import os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.city.city_engine import EnhancedCityEngine
from backend.city.city_event import CityEvent

from backend.auth.permissions import require_permission
from backend.auth.agent_auth import require_agent
from backend.auth.simulation_auth import require_simulation


router = APIRouter(
    prefix="/city",
    tags=["Smart City Cyber Defense"]
)

city = EnhancedCityEngine()
simulation_city = EnhancedCityEngine()


class CityEventRequest(BaseModel):

    asset_id: str
    event_type: str

    source_ip: str | None = None
    destination_ip: str | None = None

    details: str = ""

    telemetry: dict[str, float] = Field(
        default_factory=dict
    )


class ContainmentRequest(BaseModel):

    approved: bool = False

    # Act on an incident that is not verified yet (SOC commander only)
    override_reason: str = Field(default="", max_length=500)


def enforce_verification_gate(engine, asset_id, user, override_reason=""):
    """False-alarm gate: no isolation for an incident that is not verified.

    Raises 409 unless every open incident on the asset is CONFIRMED, or the
    user may override and wrote why (the override is recorded)."""

    from backend.auth.permissions import has_permission
    from backend.city.city_verification import gate, gate_message

    blocking = gate(engine, asset_id)

    if not blocking:
        return None

    if override_reason.strip() and has_permission(user["role"], "gate:override"):
        continuity = engine.get_continuity()
        engine.monitoring.record_action(asset_id, "GATE_OVERRIDE", {
            "executed": True,
            "reason": f"{user['user_id']}: {override_reason.strip()}",
            "continuity_before": continuity,
            "continuity_after": continuity,
        })
        return {"overridden": True, "reason": override_reason.strip()}

    raise HTTPException(status_code=409, detail=gate_message(asset_id, blocking))


class RecoveryRequest(BaseModel):

    threat_removed: bool = False
    integrity_verified: bool = False
    health_check_passed: bool = False
    approved: bool = False


@router.get("/status")
async def get_city_status(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_city_status()


@router.get("/assets")
async def get_assets(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_assets()


@router.get("/events")
async def get_events(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_events()


@router.post("/events")
async def receive_city_event(
    request: CityEventRequest,
    agent: bool = Depends(require_agent)
):

    try:

        event = CityEvent(
            asset_id=request.asset_id,
            event_type=request.event_type,
            source_ip=request.source_ip,
            destination_ip=request.destination_ip,
            details=request.details,
            telemetry=request.telemetry
        )

        return city.process_event(event)

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/incidents")
async def get_incidents(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_incidents()


@router.get("/continuity")
async def get_continuity(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_continuity()


@router.get("/assets/{asset_id}/recommendation")
async def get_recommendation(
    asset_id: str,
    analyst: dict = Depends(require_permission("city:view"))
):

    try:

        action = (
            city.containment_engine.recommend_action(
                asset_id
            )
        )

        return {
            "asset_id": asset_id,
            "recommendation": action
        }

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@router.post("/assets/{asset_id}/contain")
async def contain_asset(
    asset_id: str,
    request: ContainmentRequest,
    analyst: dict = Depends(require_permission("response:execute"))
):

    raise HTTPException(
        status_code=409,
        detail="Approved response plan required"
    )


@router.post("/assets/{asset_id}/recover")
async def recover_asset(
    asset_id: str,
    request: RecoveryRequest,
    analyst: dict = Depends(require_permission("response:execute"))
):

    raise HTTPException(
        status_code=409,
        detail="Approved response plan required"
    )


@router.get("/recovery-records")
async def get_recovery_records(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_recovery_records()


@router.get("/recovery-priorities")
async def get_recovery_priorities(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_recovery_priorities()


@router.get("/recovery-plan")
async def get_recovery_plan(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.get_recovery_plan()

class CityTelemetryRequest(BaseModel):

    asset_id: str

    source_ip: str | None = None

    destination_ip: str | None = None

    telemetry: dict[str, float] = Field(
        default_factory=dict
    )


@router.post("/telemetry")
async def receive_city_telemetry(
    request: CityTelemetryRequest,
    agent: bool = Depends(require_agent)
):

    try:

        return city.process_telemetry(
            asset_id=request.asset_id,
            telemetry=request.telemetry,
            source_ip=request.source_ip,
            destination_ip=request.destination_ip
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/continuity-history")
async def get_continuity_history(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.monitoring.get_continuity_history()


@router.get("/action-history")
async def get_action_history(
    analyst: dict = Depends(require_permission("city:view"))
):

    return city.monitoring.get_action_history()


@router.post("/simulation/events")
async def receive_simulated_city_event(
    request: CityEventRequest,
    simulation: bool = Depends(require_simulation)
):

    try:

        event = CityEvent(
            asset_id=request.asset_id,
            event_type=request.event_type,
            source_ip=request.source_ip,
            destination_ip=request.destination_ip,
            details=request.details,
            telemetry=request.telemetry
        )

        result = simulation_city.process_event(event)

        result["execution_mode"] = "SIMULATION"

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/simulation/status")
async def get_simulated_city_status(
    analyst: dict = Depends(require_permission("city:view"))
):

    if os.getenv("SIMULATION_ENABLED", "false").lower() != "true":
        raise HTTPException(
            status_code=403,
            detail="Simulation disabled"
        )

    result = simulation_city.get_city_status()

    result["execution_mode"] = "SIMULATION"

    return result


# ==========================================================
# Simulation integration glue (recovery & dashboard group)
# These endpoints act ONLY on the isolated simulation engine,
# never on the real city engine, so the demo can show the
# full Detect -> Contain -> Recover cycle end to end.
# ==========================================================

def ensure_simulation_enabled():

    if os.getenv("SIMULATION_ENABLED", "false").lower() != "true":
        raise HTTPException(
            status_code=403,
            detail="Simulation disabled"
        )


@router.post("/simulation/telemetry")
async def receive_simulated_city_telemetry(
    request: CityTelemetryRequest,
    simulation: bool = Depends(require_simulation)
):
    # Used by simulator/city_telemetry_simulator.py, which
    # authenticates with X-Simulation-Key.

    try:

        result = simulation_city.process_telemetry(
            asset_id=request.asset_id,
            telemetry=request.telemetry,
            source_ip=request.source_ip,
            destination_ip=request.destination_ip
        )

        result["execution_mode"] = "SIMULATION"

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.post("/simulation/assets/{asset_id}/contain")
async def contain_simulated_asset(
    asset_id: str,
    request: ContainmentRequest,
    analyst: dict = Depends(require_permission("response:execute"))
):

    ensure_simulation_enabled()

    if simulation_city.registry.get_asset(asset_id) is None:
        raise HTTPException(status_code=404, detail="Unknown city asset")

    override = None
    if request.approved:
        override = enforce_verification_gate(
            simulation_city, asset_id, analyst, request.override_reason
        )

    result = simulation_city.contain_asset(
        asset_id,
        approved=request.approved
    )

    if override:
        result["gate_override"] = override

    result["execution_mode"] = "SIMULATION"

    return result


@router.get("/simulation/assets/{asset_id}/recovery-execution")
async def get_simulated_recovery_execution(
    asset_id: str,
    analyst: dict = Depends(require_permission("city:view"))
):
    # Preview of the recovery execution steps for one asset.

    ensure_simulation_enabled()

    try:
        return simulation_city.recovery_engine.get_execution_plan(asset_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post("/simulation/assets/{asset_id}/recover")
async def recover_simulated_asset(
    asset_id: str,
    request: RecoveryRequest,
    analyst: dict = Depends(require_permission("response:execute"))
):

    ensure_simulation_enabled()

    try:

        result = simulation_city.recover_asset(
            asset_id,
            threat_removed=request.threat_removed,
            integrity_verified=request.integrity_verified,
            health_check_passed=request.health_check_passed,
            approved=request.approved
        )

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    result["execution_mode"] = "SIMULATION"

    return result


@router.get("/simulation/recovery-priorities")
async def get_simulated_recovery_priorities(
    analyst: dict = Depends(require_permission("city:view"))
):

    ensure_simulation_enabled()

    return simulation_city.get_recovery_priorities()


@router.get("/simulation/recovery-plan")
async def get_simulated_recovery_plan(
    analyst: dict = Depends(require_permission("city:view"))
):

    ensure_simulation_enabled()

    return simulation_city.get_recovery_plan()


class CloseIncidentRequest(BaseModel):

    reason: str  # RESOLVED or FALSE_POSITIVE
    note: str = ""


def _close_incident(engine, incident_id, request, analyst):

    try:
        result = engine.close_incident(
            incident_id,
            request.reason,
            note=request.note,
            closed_by=str(analyst.get("sub") or analyst.get("user_id") or "")
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown incident")
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    return result


@router.post("/incidents/{incident_id}/close")
async def close_incident(
    incident_id: str,
    request: CloseIncidentRequest,
    analyst: dict = Depends(require_permission("incident:close"))
):

    return _close_incident(city, incident_id, request, analyst)


@router.post("/simulation/incidents/{incident_id}/close")
async def close_simulated_incident(
    incident_id: str,
    request: CloseIncidentRequest,
    analyst: dict = Depends(require_permission("incident:close"))
):

    ensure_simulation_enabled()

    result = _close_incident(simulation_city, incident_id, request, analyst)

    result["execution_mode"] = "SIMULATION"

    return result


# ==========================================================
# Raw log ingestion (simulation city only)
# Devices ship raw syslog lines; backend/city/city_log_pipeline.py
# parses them and its detection rules decide what becomes an event.
# Used by simulator/city_log_attack.py.
# ==========================================================

from backend.city.city_log_pipeline import CityLogPipeline

simulation_logs = CityLogPipeline(simulation_city)


class LogBatchRequest(BaseModel):

    lines: list[str] = Field(default_factory=list, max_length=2000)


@router.post("/simulation/logs")
async def ingest_simulated_logs(
    request: LogBatchRequest,
    simulation: bool = Depends(require_simulation)
):

    result = simulation_logs.ingest(request.lines)

    result["execution_mode"] = "SIMULATION"

    return result


@router.post("/simulation/logs/reset")
async def reset_simulated_city_for_logs(
    simulation: bool = Depends(require_simulation)
):
    # Start a log scenario from a clean, healthy simulated city.

    from backend.integration.plugins import apply_plugins

    simulation_city.__init__()
    apply_plugins(simulation_city)
    simulation_logs.reset()

    return {"reset": True, "continuity": simulation_city.get_continuity()}


@router.get("/simulation/logs")
async def get_simulated_logs(
    limit: int = 150,
    analyst: dict = Depends(require_permission("city:view"))
):

    ensure_simulation_enabled()

    return simulation_logs.summary(limit=max(1, min(limit, 400)))


# ==================================================
# Scoped Asset Access - RBAC (from PR #14)
# ASSET_OWNER / ASSET_OPERATOR see only the systems the system
# administrator assigned to them; the SOC roles see every system.
# ==================================================

from backend.auth.auth_routes import (
    get_current_user,
    require_asset_permission,
    ownership
)

from backend.auth.permissions import has_permission as role_has_permission


def scoped_asset_data(asset):
    return {
        "asset_id": asset.asset_id,
        "name": asset.name,
        "asset_type": asset.asset_type,
        "criticality": asset.criticality,
        "backup_available": asset.backup_available,
        "backup_active": asset.backup_active,
        "operational_status": asset.operational_status,
        "security_status": asset.security_status,
        "risk_score": asset.risk_score,
        "isolated": asset.isolated
    }


def scoped_event_data(event):

    return {
        "event_id": event.event_id,
        "asset_id": event.asset_id,
        "incident_id": event.incident_id,
        "event_type": event.event_type,
        "timestamp": event.timestamp.isoformat(),
        "risk_score": event.risk_score,
        "risk_level": event.risk_level,
        "details": event.details,
        "risk_breakdown": getattr(
            event, "risk_breakdown", {}
        ),
        "classification": getattr(
            event, "classification", None
        )
    }


@router.get("/my-assets")
async def get_my_assets(
    user: dict = Depends(get_current_user)
):

    if not role_has_permission(user["role"], "asset:read"):
        raise HTTPException(
            status_code=403,
            detail="Permission denied"
        )

    asset_ids = sorted(city.registry.assets)

    result = []

    for asset_id in asset_ids:

        if not ownership.can_access(
            user["user_id"], asset_id
        ):
            continue

        asset = city.registry.get_asset(asset_id)

        if asset is not None:
            result.append(scoped_asset_data(asset))

    return {
        "user_id": user["user_id"],
        "role": user["role"],
        "count": len(result),
        "assets": result
    }


@router.get("/my-assets/{asset_id}")
async def get_my_asset(
    asset_id: str,
    source: str = "REAL",
    user: dict = Depends(
        require_asset_permission("asset:read")
    )
):

    if source == "SIMULATION":
        ensure_simulation_enabled()
        engine = simulation_city

    elif source == "REAL":
        engine = city

    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid source"
        )

    asset = engine.registry.get_asset(asset_id)

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown asset"
        )

    events = [
        scoped_event_data(event)
        for event in engine.correlator.events
        if event.asset_id == asset_id
    ]

    incidents = {}

    for event in events:

        incident_id = event["incident_id"]

        if incident_id is None:
            continue

        incidents.setdefault(
            incident_id, []
        ).append(event)

    return {
        "asset": scoped_asset_data(asset),
        "source": source,
        "events": events,
        "incidents": [
            {
                "incident_id": incident_id,
                "asset_id": asset_id,
                "event_count": len(items),
                "risk_score": max(
                    item["risk_score"]
                    for item in items
                ),
                "events": items
            }
            for incident_id, items in incidents.items()
        ]
    }


# ==================================================
# Asset Assistance
# ==================================================

from typing import Literal
from contextlib import closing
from backend.database.db_manager import DatabaseManager

assistance_db = DatabaseManager()

ASSISTANCE_PERMISSIONS = {
    "REPORT": "incident:report",
    "COMMENT": "incident:comment",
    "RECOMMEND": "response:recommend"
}


class AssetAssistanceRequest(BaseModel):

    action_type: Literal[
        "REPORT", "COMMENT", "RECOMMEND"
    ]

    source: Literal[
        "REAL", "SIMULATION"
    ] = "REAL"

    incident_id: str | None = Field(
        default=None,
        max_length=128
    )

    content: str = Field(
        min_length=1,
        max_length=2000
    )


@router.get("/my-assets/{asset_id}/assistance")
async def get_asset_assistance(
    asset_id: str,
    source: Literal["REAL", "SIMULATION"] = "REAL",
    user: dict = Depends(
        require_asset_permission("asset:read")
    )
):

    if source == "SIMULATION":
        ensure_simulation_enabled()

    if city.registry.get_asset(asset_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown asset"
        )

    with closing(assistance_db.connect()) as conn:

        conn.row_factory = __import__("sqlite3").Row

        rows = conn.execute("""
            SELECT id, user_id, asset_id,
                   incident_id, source,
                   action_type, content, created_at
            FROM asset_assistance
            WHERE asset_id = ? AND source = ?
            ORDER BY id DESC
            LIMIT 200
        """, (asset_id, source)).fetchall()

        return [dict(row) for row in rows]


@router.post("/my-assets/{asset_id}/assistance")
async def create_asset_assistance(
    asset_id: str,
    request: AssetAssistanceRequest,
    user: dict = Depends(get_current_user)
):

    permission = ASSISTANCE_PERMISSIONS[
        request.action_type
    ]

    if not ownership.can_access(
        user["user_id"],
        asset_id,
        permission
    ):
        raise HTTPException(
            status_code=403,
            detail="Asset assistance denied"
        )

    engine = city

    if request.source == "SIMULATION":
        ensure_simulation_enabled()
        engine = simulation_city

    if engine.registry.get_asset(asset_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown asset"
        )

    if request.action_type in {"COMMENT", "RECOMMEND"}:
        if not request.incident_id:
            raise HTTPException(
                status_code=400,
                detail="Incident ID required"
            )

    if request.incident_id:

        events = engine.correlator.get_incidents().get(
            request.incident_id, []
        )

        if not any(
            event.asset_id == asset_id
            for event in events
        ):
            raise HTTPException(
                status_code=404,
                detail="Incident not found for this asset"
            )

    content = request.content.strip()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Content required"
        )

    with closing(assistance_db.connect()) as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        with conn:

            cursor = conn.execute("""
                INSERT INTO asset_assistance (
                    user_id,
                    asset_id,
                    incident_id,
                    source,
                    action_type,
                    content
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                user["user_id"],
                asset_id,
                request.incident_id,
                request.source,
                request.action_type,
                content
            ))

            record_id = cursor.lastrowid

    return {
        "id": record_id,
        "asset_id": asset_id,
        "action_type": request.action_type,
        "status": "RECORDED"
    }


@router.get("/my-assets/{asset_id}/response-progress")
async def get_asset_response_progress(
    asset_id: str,
    source: Literal["REAL", "SIMULATION"] = "REAL",
    user: dict = Depends(
        require_asset_permission("response:read")
    )
):
    import json

    if source == "SIMULATION":
        ensure_simulation_enabled()

    if city.registry.get_asset(asset_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown asset"
        )

    with closing(assistance_db.connect()) as conn:
        rows = conn.execute("""
            SELECT plan_id, incident_id,
                   status, created_at, payload
            FROM response_plans
            WHERE asset_id = ? AND source = ?
            ORDER BY created_at DESC
            LIMIT 100
        """, (asset_id, source)).fetchall()

    result = []

    for row in rows:
        payload = json.loads(row[4])
        steps = payload.get("steps", [])

        result.append({
            "plan_id": row[0],
            "incident_id": row[1],
            "asset_id": asset_id,
            "source": source,
            "status": row[2],
            "created_at": row[3],
            "total_steps": len(steps),
            "verified_steps": sum(
                step.get("status") == "VERIFIED"
                for step in steps
            ),
            "steps": [
                {
                    "action": step.get("action"),
                    "status": step.get("status")
                }
                for step in steps
            ]
        })

    return result


@router.get("/assistance-inbox")
def assistance_inbox(
    analyst: dict = Depends(require_permission("assistance:inbox"))
):
    with closing(assistance_db.connect()) as conn:
        conn.row_factory = __import__("sqlite3").Row
        rows = conn.execute("""
            SELECT id, user_id, asset_id, incident_id,
                   source, action_type, content, created_at
            FROM asset_assistance
            ORDER BY id DESC
            LIMIT 200
        """).fetchall()

    return [dict(row) for row in rows]
