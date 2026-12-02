from enum import Enum


class Role(str, Enum):

    SYSTEM_ADMIN = "SYSTEM_ADMIN"
    SOC_ANALYST = "SOC_ANALYST"
    ASSET_OPERATOR = "ASSET_OPERATOR"
    ASSET_OWNER = "ASSET_OWNER"


READ_PERMISSIONS = {
    "asset.read",
    "event.read",
    "risk.read",
    "response.read"
}

OPERATOR_PERMISSIONS = READ_PERMISSIONS | {
    "asset.health_check",
    "incident.report",
    "incident.comment",
    "response.recommend"
}

SOC_PERMISSIONS = OPERATOR_PERMISSIONS | {
    "asset.read_all",
    "incident.investigate",
    "incident.close",
    "response.create",
    "response.approve",
    "response.execute",
    "response.close",
    "asset.contain",
    "asset.recover"
}

ADMIN_PERMISSIONS = SOC_PERMISSIONS | {
    "user.create",
    "user.manage",
    "role.manage",
    "asset.assign",
    "policy.manage",
    "automation.manage",
    "integration.manage",
    "audit.read"
}

ROLE_PERMISSIONS = {
    Role.SYSTEM_ADMIN: ADMIN_PERMISSIONS,
    Role.SOC_ANALYST: SOC_PERMISSIONS,
    Role.ASSET_OPERATOR: OPERATOR_PERMISSIONS,
    Role.ASSET_OWNER: READ_PERMISSIONS
}


def has_permission(role, permission):

    return permission in ROLE_PERMISSIONS.get(
        role, set()
    )


def requires_asset_scope(role):

    return role not in {
        Role.SYSTEM_ADMIN,
        Role.SOC_ANALYST
    }
