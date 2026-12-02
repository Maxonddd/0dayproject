
import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from pydantic import BaseModel, Field

from backend.auth.auth_manager import AuthManager
from backend.auth.permissions import ROLES, ROLE_LABELS, permissions_for
from backend.database.db_manager import DatabaseManager


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

logger = logging.getLogger(__name__)

db = DatabaseManager()
auth = AuthManager()

security = HTTPBearer(auto_error=False)

dummy_hash = auth.hash_password(
    "sentinelflow-invalid-account"
)


class LoginRequest(BaseModel):

    user_id: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024)


# ==========================
# Authentication Monitoring
# ==========================

def record_login_event(
    http_request,
    user_id,
    event_type,
    details
):

    ip_address = (
        http_request.client.host
        if http_request.client is not None
        else "UNKNOWN"
    )

    try:

        event_service = (
            http_request.app.state.event_service
        )

        event_service.process_event(
            user_id=user_id,
            ip_address=ip_address,
            event_type=event_type,
            details=details,
            source="AUTHENTICATION"
        )

    except Exception:

        logger.error(
            "Failed to record authentication event"
        )


# ==========================
# Login
# ==========================

@router.post("/login")
def login(
    request: LoginRequest,
    http_request: Request
):

    user = db.get_user(request.user_id)

    password_hash = (
        user["password_hash"]
        if user is not None
        else dummy_hash
    )

    valid_password = auth.verify_password(
        request.password,
        password_hash
    )

    if user is None or not valid_password:

        record_login_event(
            http_request=http_request,
            user_id=request.user_id,
            event_type="LOGIN_FAILED",
            details="Authentication attempt failed"
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    token = auth.create_token(
        user["user_id"],
        user["role"]
    )

    record_login_event(
        http_request=http_request,
        user_id=user["user_id"],
        event_type="LOGIN_SUCCESS",
        details="Authentication successful"
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user["user_id"],
        "role": user["role"],
        "role_label": ROLE_LABELS.get(user["role"], user["role"]),
        "permissions": permissions_for(user["role"])
    }


# ==========================
# Authentication
# ==========================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    if credentials is None:

        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )

    payload = auth.verify_token(
        credentials.credentials
    )

    if payload is None:

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = db.get_user(payload["sub"])

    if user is None or user["role"] != payload["role"]:

        raise HTTPException(
            status_code=401,
            detail="Invalid account"
        )

    return {
        "user_id": user["user_id"],
        "role": user["role"]
    }


# ==========================
# Analyst Authorization
# ==========================

def require_analyst(
    user: dict = Depends(get_current_user)
):

    if user["role"] != "ANALYST":

        raise HTTPException(
            status_code=403,
            detail="Analyst privileges required"
        )

    return user


# ==========================
# Employee Authorization
# ==========================

def require_employee(
    user: dict = Depends(get_current_user)
):

    if user["role"] != "EMPLOYEE":

        raise HTTPException(
            status_code=403,
            detail="Employee privileges required"
        )

    return user


# ==========================
# Current User
# ==========================

@router.get("/me")
def get_profile(
    user: dict = Depends(get_current_user)
):

    return {
        **user,
        "role_label": ROLE_LABELS.get(user["role"], user["role"]),
        "permissions": permissions_for(user["role"])
    }


@router.get("/roles")
def get_roles():
    """Public: which roles exist and what each one may do."""

    return {
        role: {
            "label": ROLE_LABELS[role],
            "permissions": permissions_for(role)
        }
        for role in ROLES
    }
