from fastapi import APIRouter, Depends, HTTPException

from backend.auth.auth_routes import require_analyst
from backend.response.action_queue import ActionQueue


router = APIRouter(
    prefix="/actions",
    tags=["Action Queue"]
)


queue = ActionQueue()


@router.get("/")
def get_actions(
    analyst: dict = Depends(require_analyst)
):

    return queue.get_actions()


@router.get("/{action_id}")
def get_action(
    action_id: str,
    analyst: dict = Depends(require_analyst)
):

    action = queue.get_action(action_id)

    if action is None:

        raise HTTPException(
            status_code=404,
            detail="Action not found"
        )

    return action