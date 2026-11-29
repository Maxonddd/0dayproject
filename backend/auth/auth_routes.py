from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from backend.auth.auth_manager import AuthManager
from backend.database.db_manager import DatabaseManager


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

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
# Login
# ==========================

@router.post("/login")
def login(request: LoginRequest):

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

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    token = auth.create_token(
        user["user_id"],
        user["role"]
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user["user_id"],
        "role": user["role"]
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

    return user