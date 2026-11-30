import os

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.auth.auth_routes import require_analyst

from backend.city.city_routes import city, simulation_city

from backend.response.response_plan_manager import (
    ResponsePlanManager
)

from backend.response.response_plan_store import (
    ResponsePlanStore
)


router = APIRouter(
    prefix="/response-plans",
    tags=["Response Plans"]
)

manager = ResponsePlanManager()
store = ResponsePlanStore()


class GeneratePlanRequest(BaseModel):

    incident_id: str = Field(
        min_length=1,
        max_length=128
    )

    asset_id: str = Field(
        min_length=1,
        max_length=64
    )


def resolve_incident(incident_id):

    real_incidents = city.correlator.get_incidents()

    simulated_incidents = (
        simulation_city.correlator.get_incidents()
    )

    in_real = incident_id in real_incidents

    in_simulation = incident_id in simulated_incidents

    if in_real and in_simulation:

        raise HTTPException(
            status_code=409,
            detail="Ambiguous incident source"
        )

    if in_real:

        return city, "REAL"

    if in_simulation:

        enabled = (
            os.getenv(
                "SIMULATION_ENABLED", "false"
            ).lower() == "true"
        )

        if not enabled:

            raise HTTPException(
                status_code=403,
                detail="Simulation disabled"
            )

        return simulation_city, "SIMULATION"

    raise HTTPException(
        status_code=404,
        detail="Incident not found"
    )


@router.get("/")
async def get_plans(
    analyst: dict = Depends(require_analyst)
):

    return store.get_plans()


@router.get("/{plan_id}")
async def get_plan(
    plan_id: str,
    analyst: dict = Depends(require_analyst)
):

    plan = store.get_plan(plan_id)

    if plan is None:

        raise HTTPException(
            status_code=404,
            detail="Response plan not found"
        )

    return plan


@router.post("/generate")
async def generate_plan(
    request: GeneratePlanRequest,
    analyst: dict = Depends(require_analyst)
):

    engine, source = resolve_incident(
        request.incident_id
    )

    try:

        plan = manager.generate_plan(
            city=engine,
            incident_id=request.incident_id,
            asset_id=request.asset_id,
            source=source
        )

        return store.save_plan(plan)

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.post("/{plan_id}/approve")
async def approve_plan(
    plan_id: str,
    analyst: dict = Depends(require_analyst)
):

    try:

        return store.approve_plan(
            plan_id=plan_id,
            analyst_id=analyst["user_id"]
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.post("/{plan_id}/start")
async def start_plan(
    plan_id: str,
    analyst: dict = Depends(require_analyst)
):

    plan = store.get_plan(plan_id)

    if plan is None:

        raise HTTPException(
            status_code=404,
            detail="Response plan not found"
        )

    engine, source = resolve_incident(
        plan["incident_id"]
    )

    if source != plan["source"]:

        raise HTTPException(
            status_code=409,
            detail="Incident source mismatch"
        )

    try:

        manager.generate_plan(
            city=engine,
            incident_id=plan["incident_id"],
            asset_id=plan["asset_id"],
            source=source
        )

        return store.start_plan(plan_id)

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.post("/{plan_id}/close")
async def close_plan(
    plan_id: str,
    analyst: dict = Depends(require_analyst)
):

    if store.get_plan(plan_id) is None:

        raise HTTPException(
            status_code=404,
            detail="Response plan not found"
        )

    try:

        return store.close_plan(
            plan_id=plan_id,
            analyst_id=analyst["user_id"]
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )
