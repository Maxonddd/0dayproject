from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response
)

from pydantic import BaseModel, Field

from backend.auth.executor_auth import require_executor
from backend.response.response_plan_store import ResponsePlanStore


router = APIRouter(
    prefix="/executor",
    tags=["Executor"]
)

store = ResponsePlanStore()
queue = store.queue

EXECUTOR_ID = "sentinel-executor-01"


class CompleteActionRequest(BaseModel):

    action_id: str = Field(
        min_length=1,
        max_length=64
    )

    claim_token: str = Field(
        min_length=64,
        max_length=64,
        pattern=r"^[0-9a-f]{64}$"
    )

    result: dict


@router.post("/claim")
def claim_action(
    response: Response,
    authenticated: bool = Depends(require_executor)
):

    response.headers["Cache-Control"] = "no-store"

    try:

        action = queue.claim_action(
            EXECUTOR_ID
        )

    except ValueError:

        raise HTTPException(
            status_code=409,
            detail="Action cannot be claimed"
        )

    return {
        "executor_id": EXECUTOR_ID,
        "action": action
    }


@router.post("/complete")
def complete_action(
    request: CompleteActionRequest,
    response: Response,
    authenticated: bool = Depends(require_executor)
):

    response.headers["Cache-Control"] = "no-store"

    try:

        action = queue.complete_action(
            action_id=request.action_id,
            result=request.result,
            executor_id=EXECUTOR_ID,
            claim_token=request.claim_token
        )

    except ValueError:

        raise HTTPException(
            status_code=409,
            detail="Action completion rejected"
        )

    return {
        "executor_id": EXECUTOR_ID,
        "action": action
    }