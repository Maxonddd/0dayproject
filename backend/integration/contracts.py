"""
Integration contracts: the data formats every group sends and receives.

If your group produces or consumes data, use these models. They are also
served as JSON Schema at GET /integration/contracts so non-Python code
(frontend, other services) can validate against the same definitions.
"""

from typing import Literal

from pydantic import BaseModel, Field


AssetType = Literal["MUNICIPAL_IT", "TRAFFIC", "CCTV", "IOT", "WATER", "POWER", "COMMS"]

EventType = Literal[
    "NORMAL_ACTIVITY",
    "SERVICE_TIMEOUT",
    "VIDEO_STREAM_LOST",
    "TELEMETRY_ANOMALY",
    "INVALID_SIGNAL_STATE",
    "UNUSUAL_CONNECTION",
    "UNAUTHORIZED_ACCESS",
    "MALICIOUS_ACTIVITY",
]

RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]

RecoveryStage = Literal["AT_RISK", "OUTAGE", "CONTAINED", "RECOVERED", "HEALTHY"]


# ---------- Smart city data group -> backend ----------

class AssetDefinition(BaseModel):
    """One city system (camera, controller, server, sensor...)."""

    asset_id: str = Field(min_length=1, max_length=64, examples=["TRF-003"])
    name: str = Field(examples=["Ben Gurion Junction Controller"])
    asset_type: AssetType
    criticality: int = Field(ge=1, le=5, description="1 = low, 5 = life-critical")
    dependencies: list[str] = Field(default_factory=list, description="asset_ids this asset needs to work")
    backup_available: bool = False


class IntegrationEvent(BaseModel):
    """A security / operational event about one asset.

    Send either `event_type` (already classified) or only `telemetry`
    (the backend classifies it with CityTelemetryEngine).
    """

    asset_id: str
    event_type: EventType | None = None
    source_ip: str | None = None
    destination_ip: str | None = None
    details: str = ""
    telemetry: dict[str, float] = Field(default_factory=dict, examples=[{"packet_rate": 1500, "failed_connections": 12}])
    source_group: str | None = Field(default=None, description="who produced it, e.g. 'data', 'simulator'")


class EventBatch(BaseModel):
    events: list[IntegrationEvent] = Field(min_length=1, max_length=500)


# ---------- Risk assessment group ----------

class RiskAssessment(BaseModel):
    """What a risk scorer returns for one event."""

    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel | None = Field(default=None, description="derived from the score when omitted")
    reasons: list[str] = Field(default_factory=list, description="human-readable explanation, shown to analysts")


# ---------- Recovery group (roles 1 & 2) ----------

class RecoveryQueueItem(BaseModel):
    """One entry of the ordered recovery plan (role 1 output)."""

    rank: int
    asset_id: str
    priority: float
    stage: RecoveryStage
    blocked_by: list[str] = Field(default_factory=list)
    recommendation: str
    next_step: str


class AssetHealth(BaseModel):
    """Health of one asset (role 2 output)."""

    asset_id: str
    available: bool
    operational_status: str
    security_status: str
    checks: dict[str, bool] = Field(default_factory=dict)
    notes: str = ""


def risk_level_for(score: int) -> str:
    # Same thresholds as backend/city/city_detection_engine.py
    if score >= 85:
        return "CRITICAL"
    if score >= 65:
        return "HIGH"
    if score >= 30:
        return "MEDIUM"
    return "LOW"


ALL_CONTRACTS = {
    "AssetDefinition": AssetDefinition,
    "IntegrationEvent": IntegrationEvent,
    "EventBatch": EventBatch,
    "RiskAssessment": RiskAssessment,
    "RecoveryQueueItem": RecoveryQueueItem,
    "AssetHealth": AssetHealth,
}
