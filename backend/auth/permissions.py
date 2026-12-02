"""
User roles and what each one may do (RBAC).

Every person gets their own account with one role. The backend checks the
permission on every endpoint; the frontend only hides what a role cannot do.

  ANALYST     SOC commander (shift lead). Everything: verify, contain,
              recover, close incidents, override the false-alarm gate.
              The existing soc_admin account keeps this role.
  OPERATOR    SOC operator. Watches the city, investigates, verifies
              incidents and sends field checks. Cannot isolate or restore.
  FIELD_TECH  Field technician. Sees only the field tasks for the city,
              acknowledges them and reports what was found on site.
  MANAGER     City manager / emergency management. Read-only city-wide
              (macro) view: continuity, incidents, tasks, results.
  EMPLOYEE    Municipal employee (existing SOC user-behaviour workspace).

Added from PR #14 (Matan: asset ownership and system administration):

  SYSTEM_ADMIN    System administrator. Everything the SOC commander can
                  do, plus creating users, assigning systems to asset
                  owners/operators and reading the audit log.
  ASSET_OPERATOR  Operator of specific city systems (assigned by the admin).
                  Sees only their own systems, and can report a problem,
                  comment on an incident or recommend a response for them.
  ASSET_OWNER     Owner of specific city systems. Read-only view of their
                  own systems and of the response progress on them.
"""

from fastapi import Depends, HTTPException


ROLES = (
    "ANALYST", "OPERATOR", "FIELD_TECH", "MANAGER", "EMPLOYEE",
    "SYSTEM_ADMIN", "ASSET_OPERATOR", "ASSET_OWNER",
)

# Roles that see every city system (no per-asset assignment needed).
GLOBAL_ROLES = {"ANALYST", "SYSTEM_ADMIN"}

# Roles that see only the systems assigned to them (asset_ownership table).
ASSET_SCOPED_ROLES = {"ASSET_OPERATOR", "ASSET_OWNER"}

ROLE_LABELS = {
    "ANALYST": "SOC commander",
    "OPERATOR": "SOC operator",
    "FIELD_TECH": "Field technician",
    "MANAGER": "City manager",
    "EMPLOYEE": "Municipal employee",
    "SYSTEM_ADMIN": "System administrator",
    "ASSET_OPERATOR": "Asset operator",
    "ASSET_OWNER": "Asset owner",
}

# permission -> roles that hold it
PERMISSIONS = {
    # see the city dashboard, incidents, stories, logs, recovery plan
    "city:view": {"ANALYST", "OPERATOR", "MANAGER"},
    # mark an incident confirmed / suspected false alarm, ask for a field check
    "incident:verify": {"ANALYST", "OPERATOR"},
    # isolate a system, run recovery, execute the recovery queue
    "response:execute": {"ANALYST"},
    # close an incident (handled / false positive)
    "incident:close": {"ANALYST"},
    # act on an incident that is not verified yet (with a written reason)
    "gate:override": {"ANALYST"},
    # declare a planned maintenance window on a system
    "maintenance:manage": {"ANALYST", "OPERATOR"},
    # reset the simulated city
    "simulation:reset": {"ANALYST"},
    # see the field task board
    "tasks:view": {"ANALYST", "OPERATOR", "MANAGER", "FIELD_TECH"},
    # create / assign field tasks
    "tasks:assign": {"ANALYST", "OPERATOR"},
    # acknowledge a task and report the result from the field
    "tasks:work": {"ANALYST", "FIELD_TECH"},

    # --- per-asset access (PR #14). Global roles see every asset;
    # ASSET_* roles only the assets assigned to them.
    # read an asset, its events and incidents
    "asset:read": {"ANALYST", "ASSET_OPERATOR", "ASSET_OWNER"},
    # read the response-plan progress on an asset
    "response:read": {"ANALYST", "ASSET_OPERATOR", "ASSET_OWNER"},
    # report a problem on an asset
    "incident:report": {"ANALYST", "ASSET_OPERATOR"},
    # comment on an incident on an asset
    "incident:comment": {"ANALYST", "ASSET_OPERATOR"},
    # recommend a response for an incident on an asset
    "response:recommend": {"ANALYST", "ASSET_OPERATOR"},
    # read reports / comments / recommendations sent by asset operators
    "assistance:inbox": {"ANALYST", "OPERATOR"},

    # --- system administration (PR #14)
    # create users and assign assets to asset owners / operators
    "users:manage": {"SYSTEM_ADMIN"},
    # read the full audit log
    "audit:read": {"ANALYST", "SYSTEM_ADMIN"},
}

# The system administrator can do everything the SOC commander can.
for _roles in PERMISSIONS.values():
    if "ANALYST" in _roles:
        _roles.add("SYSTEM_ADMIN")


def permissions_for(role):
    return sorted(p for p, roles in PERMISSIONS.items() if role in roles)


def has_permission(role, permission):
    return role in PERMISSIONS.get(permission, set())


def require_permission(permission):
    """FastAPI dependency: the signed-in user must hold `permission`."""

    if permission not in PERMISSIONS:
        raise ValueError(f"Unknown permission {permission}")

    # Imported here: auth_routes imports this module.
    from backend.auth.auth_routes import get_current_user

    def dependency(user: dict = Depends(get_current_user)):
        if not has_permission(user["role"], permission):
            raise HTTPException(
                status_code=403,
                detail=f"Your role ({ROLE_LABELS.get(user['role'], user['role'])}) "
                       f"is not allowed to do this ({permission})"
            )
        return user

    return dependency
