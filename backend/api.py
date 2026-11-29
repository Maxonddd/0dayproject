from backend.database.db_manager import DatabaseManager
from pydantic import BaseModel
from backend.auth.agent_auth import require_agent
from backend.city.city_routes import router as city_router

from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
    HTTPException,
    Depends
)

from backend.auth.auth_routes import (
    router as auth_router,
    get_current_user,
    require_analyst,
    require_employee
)

from backend.realtime.connection_manager import ConnectionManager
from backend.models.security_event import SecurityEvent
from backend.collector.event_collector import EventCollector
from backend.detection.detection_engine import DetectionEngine
from backend.risk.risk_engine import RiskEngine
from backend.response.response_engine import ResponseEngine
from backend.permissions.permission_engine import PermissionEngine


app = FastAPI(title="SentinelFlow API")

manager = ConnectionManager()

db = DatabaseManager()
db.initialize()

app.include_router(auth_router)
app.include_router(city_router)

collector = EventCollector()
detector = DetectionEngine(collector)
risk_engine = RiskEngine(detector)
response_engine = ResponseEngine(risk_engine, db)

permission_engine = PermissionEngine(response_engine)


# Load historical events
for event in db.load_events():
    collector.add_event(event)


# Protected demo resources
resources = {
    "HOME": {
        "title": "Home Directory",
        "content": "Welcome to SentinelFlow."
    },

    "PERSONAL_FILES": {
        "title": "Personal Files",
        "content": [
            "personal_notes.txt",
            "profile.json"
        ]
    },

    "COMPANY_FILES": {
        "title": "Company Files",
        "content": [
            "financial_report_demo.pdf",
            "company_strategy_demo.docx",
            "employees_demo.csv"
        ]
    },

    "INTERNAL_RESOURCES": {
        "title": "Internal Resources",
        "content": [
            "Internal Dashboard",
            "Development Environment",
            "Company Database Demo"
        ]
    }
}


class EventRequest(BaseModel):

    user_id: str
    ip_address: str
    event_type: str
    details: str = ""


def serialize_event(event):

    return {
        "user_id": event.user_id,
        "ip_address": event.ip_address,
        "event_type": event.event_type,
        "details": event.details,
        "timestamp": event.timestamp.isoformat(),
        "risk_score": event.risk_score,
        "risk_level": event.risk_level,
        "action": event.action,
        "restricted": event.restricted
    }


# ==========================
# Public Health Check
# ==========================

@app.get("/")
def home():

    return {
        "system": "SentinelFlow",
        "status": "Online"
    }


# ==========================
# Event Collection
# ==========================

@app.post("/events")
async def receive_event(
    request: EventRequest,
    agent: bool = Depends(require_agent)
):

    event = SecurityEvent(
        request.user_id,
        request.ip_address,
        request.event_type,
        request.details
    )

    collector.add_event(event)

    event.risk_score = risk_engine.calculate_risk(
        event.user_id
    )

    event.risk_level = risk_engine.get_risk_level(
        event.user_id
    )

    event.action = response_engine.respond(
        event.user_id
    )

    event.restricted = response_engine.is_restricted(
        event.user_id
    )

    db.save_event(event)

    result = serialize_event(event)

    await manager.broadcast(result)

    return result


# ==========================
# Security Events
# Analyst Only
# ==========================

@app.get("/events")
async def get_events(
    analyst: dict = Depends(require_analyst)
):

    result = []

    for event in collector.events:
        result.append(serialize_event(event))

    return result


# ==========================
# User Risk
# Analyst Only
# ==========================

@app.get("/users/{user_id}/risk")
async def get_user_risk(
    user_id: str,
    analyst: dict = Depends(require_analyst)
):

    return {
        "user_id": user_id,
        "risk_score": risk_engine.calculate_risk(user_id),
        "risk_level": risk_engine.get_risk_level(user_id),
        "restricted": response_engine.is_restricted(user_id)
    }


# ==========================
# User Investigation
# Analyst Only
# ==========================

@app.get("/users/{user_id}/investigation")
async def investigate_user(
    user_id: str,
    analyst: dict = Depends(require_analyst)
):

    events = collector.get_events_by_user(user_id)

    failed_logins = 0
    successful_logins = 0
    ip_addresses = set()
    peak_risk_score = None
    timeline = []

    for event in events:

        if event.event_type == "LOGIN_FAILED":
            failed_logins += 1

        elif event.event_type == "LOGIN_SUCCESS":
            successful_logins += 1

        ip_addresses.add(event.ip_address)

        if event.risk_score is not None:

            if (
                peak_risk_score is None
                or event.risk_score > peak_risk_score
            ):

                peak_risk_score = event.risk_score

        timeline.append(serialize_event(event))

    audit_logs = []

    for log in db.load_audit_logs():

        if log["user_id"] == user_id:
            audit_logs.append(log)

    return {
        "user_id": user_id,
        "total_events": len(events),
        "failed_logins": failed_logins,
        "successful_logins": successful_logins,
        "ip_addresses": sorted(ip_addresses),
        "current_risk_score": risk_engine.calculate_risk(user_id),
        "current_risk_level": risk_engine.get_risk_level(user_id),
        "peak_risk_score": peak_risk_score,
        "restricted": response_engine.is_restricted(user_id),
        "timeline": timeline,
        "audit_logs": audit_logs
    }


# ==========================
# User Permissions
# ==========================

@app.get("/users/{user_id}/permissions")
async def get_user_permissions(
    user_id: str,
    current_user: dict = Depends(get_current_user)
):

    if (
        current_user["role"] != "ANALYST"
        and current_user["user_id"] != user_id
    ):

        raise HTTPException(
            status_code=403,
            detail="You cannot view another user's permissions"
        )

    return permission_engine.get_access_status(user_id)


# ==========================
# Protected Resources
# Employee Only
# ==========================

@app.get("/resources/{resource}")
async def access_resource(
    resource: str,
    user_id: str,
    employee: dict = Depends(require_employee)
):

    authenticated_user_id = employee["user_id"]

    # Prevent identity spoofing
    if user_id != authenticated_user_id:

        db.save_audit_log(
            user_id=authenticated_user_id,
            action="IDENTITY_MISMATCH",
            source="AUTOMATED",
            reason="Attempted access using another user identity"
        )

        raise HTTPException(
            status_code=403,
            detail="User identity mismatch"
        )

    resource = resource.upper()

    if resource not in resources:

        raise HTTPException(
            status_code=404,
            detail="Resource not found"
        )

    if not permission_engine.has_permission(
        authenticated_user_id,
        resource
    ):

        db.save_audit_log(
            user_id=authenticated_user_id,
            action="ACCESS_DENIED",
            source="AUTOMATED",
            reason=f"Access denied to {resource}"
        )

        raise HTTPException(
            status_code=403,
            detail={
                "user_id": authenticated_user_id,
                "resource": resource,
                "access": "DENIED",
                "reason": "User does not have permission"
            }
        )

    return {
        "user_id": authenticated_user_id,
        "resource": resource,
        "access": "GRANTED",
        "data": resources[resource]
    }


# ==========================
# Manual User Release
# Analyst Only
# ==========================

@app.post("/users/{user_id}/release")
async def release_user(
    user_id: str,
    analyst: dict = Depends(require_analyst)
):

    released = response_engine.release_user(user_id)

    return {
        "user_id": user_id,
        "released": released,
        "restricted": response_engine.is_restricted(user_id)
    }


# ==========================
# Restricted Users
# Analyst Only
# ==========================

@app.get("/restricted-users")
async def get_restricted_users(
    analyst: dict = Depends(require_analyst)
):

    users = db.load_restrictions()

    return {
        "count": len(users),
        "users": sorted(users)
    }


# ==========================
# Audit Trail
# Analyst Only
# ==========================

@app.get("/audit-logs")
async def get_audit_logs(
    analyst: dict = Depends(require_analyst)
):

    logs = db.load_audit_logs()

    return {
        "count": len(logs),
        "logs": logs
    }


# ==========================
# Real-Time Communication
# ==========================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):

    await websocket.close(code=1008)