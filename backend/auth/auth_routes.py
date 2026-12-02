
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
from backend.auth.permissions import ROLES, ROLE_LABELS, GLOBAL_ROLES, permissions_for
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

    # PR #14: a restricted account cannot sign in. The SOC roles are
    # exempt so the city can never be locked out of its own SOC.
    if (
        user["role"] not in GLOBAL_ROLES
        and user["user_id"] in db.load_restrictions()
    ):
        raise HTTPException(
            status_code=403,
            detail="Account restricted by SentinelFlow"
        )

    record_login_event(
        http_request=http_request,
        user_id=user["user_id"],
        event_type="LOGIN_SUCCESS",
        details="Authentication successful"
    )

    token = auth.create_token(
        user["user_id"],
        user["role"]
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

    if (
        user["role"] not in GLOBAL_ROLES
        and user["user_id"] in db.load_restrictions()
    ):
        raise HTTPException(
            status_code=401,
            detail="Account restricted by SentinelFlow"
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

    if user["role"] not in GLOBAL_ROLES:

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


# ==========================
# Per-asset authorization (PR #14)
# ==========================
# Role permissions live in backend/auth/permissions.py (require_permission).
# This adds the per-asset check: ASSET_OWNER / ASSET_OPERATOR only reach the
# systems the system administrator assigned to them.

from backend.auth.permissions import ASSET_SCOPED_ROLES, has_permission
from backend.auth.asset_ownership import AssetOwnership

ownership = AssetOwnership()


def require_asset_permission(permission):

    def authorize(
        asset_id: str,
        user: dict = Depends(get_current_user)
    ):
        if not ownership.can_access(
            user["user_id"],
            asset_id,
            permission
        ):
            raise HTTPException(
                status_code=403,
                detail="Asset access denied"
            )

        return user

    return authorize


def require_system_admin(
    user: dict = Depends(get_current_user)
):
    if not has_permission(user["role"], "users:manage"):
        raise HTTPException(
            status_code=403,
            detail="System administrator required"
        )

    return user


# ==========================
# System Administration
# ==========================

from contextlib import closing
from typing import Literal

MANAGED_CITY_ASSETS = {
    "IT-001", "TRF-001", "TRF-002",
    "CAM-001", "CAM-002", "IOT-001",
    "IOT-002", "WTR-001", "PWR-001"
}


class AdminCreateUserRequest(BaseModel):
    user_id: str = Field(
        min_length=3,
        max_length=128,
        pattern=r"^[a-zA-Z0-9_.-]+$"
    )
    password: str = Field(
        min_length=12,
        max_length=128
    )
    role: Literal[
        "ANALYST", "OPERATOR", "FIELD_TECH", "MANAGER", "EMPLOYEE",
        "SYSTEM_ADMIN", "ASSET_OPERATOR", "ASSET_OWNER"
    ]


class AdminAssignmentRequest(BaseModel):
    user_id: str
    asset_id: str


@router.get("/admin/users")
def admin_list_users(
    admin: dict = Depends(require_system_admin)
):
    with closing(db.connect()) as conn:
        rows = conn.execute("""
            SELECT user_id, role, created_at
            FROM users
            ORDER BY role, user_id
        """).fetchall()

        assignments = conn.execute("""
            SELECT user_id, asset_id
            FROM asset_ownership
            ORDER BY asset_id
        """).fetchall()

    return [
        {
            "user_id": row[0],
            "role": row[1],
            "created_at": row[2],
            "assets": [
                item[1] for item in assignments
                if item[0] == row[0]
            ]
        }
        for row in rows
    ]


@router.post("/admin/users", status_code=201)
def admin_create_user(
    request: AdminCreateUserRequest,
    admin: dict = Depends(require_system_admin)
):
    if request.user_id.lower().startswith("demo_"):
        raise HTTPException(
            status_code=400,
            detail="Reserved username"
        )

    created = db.create_user(
        request.user_id,
        auth.hash_password(request.password),
        request.role
    )

    if not created:
        raise HTTPException(
            status_code=409,
            detail="User already exists"
        )

    return {
        "user_id": request.user_id,
        "role": request.role,
        "status": "CREATED"
    }


@router.post("/admin/assignments")
def admin_assign_asset(
    request: AdminAssignmentRequest,
    admin: dict = Depends(require_system_admin)
):
    if request.asset_id not in MANAGED_CITY_ASSETS:
        raise HTTPException(
            status_code=404,
            detail="Unknown asset"
        )

    with closing(db.connect()) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        with conn:
            conn.execute("BEGIN IMMEDIATE")

            target = conn.execute("""
                SELECT role FROM users
                WHERE user_id = ?
            """, (request.user_id,)).fetchone()

            if target is None:
                raise HTTPException(
                    status_code=404,
                    detail="Unknown user"
                )

            if target[0] not in ASSET_SCOPED_ROLES:
                raise HTTPException(
                    status_code=400,
                    detail="User has global access"
                )

            conn.execute("""
                INSERT INTO asset_ownership (
                    user_id, asset_id, assigned_by
                )
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, asset_id)
                DO NOTHING
            """, (
                request.user_id,
                request.asset_id,
                admin["user_id"]
            ))

    return {
        "status": "ASSIGNED",
        "user_id": request.user_id,
        "asset_id": request.asset_id
    }


@router.delete("/admin/assignments/{user_id}/{asset_id}")
def admin_revoke_asset(
    user_id: str,
    asset_id: str,
    admin: dict = Depends(require_system_admin)
):
    with closing(db.connect()) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        with conn:
            conn.execute("BEGIN IMMEDIATE")

            target = conn.execute("""
                SELECT users.role
                FROM asset_ownership
                JOIN users USING(user_id)
                WHERE user_id = ? AND asset_id = ?
            """, (user_id, asset_id)).fetchone()

            if target is None:
                raise HTTPException(
                    status_code=404,
                    detail="Assignment not found"
                )

            count = conn.execute("""
                SELECT COUNT(*)
                FROM asset_ownership
                JOIN users USING(user_id)
                WHERE asset_id = ? AND role = ?
            """, (asset_id, target[0])).fetchone()[0]

            if count <= 1:
                raise HTTPException(
                    status_code=409,
                    detail="Assign a replacement first"
                )

            conn.execute("""
                DELETE FROM asset_ownership
                WHERE user_id = ? AND asset_id = ?
            """, (user_id, asset_id))

    return {"status": "REVOKED"}
