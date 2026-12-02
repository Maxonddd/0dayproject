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
"""

from fastapi import Depends, HTTPException


ROLES = ("ANALYST", "OPERATOR", "FIELD_TECH", "MANAGER", "EMPLOYEE")

ROLE_LABELS = {
    "ANALYST": "SOC commander",
    "OPERATOR": "SOC operator",
    "FIELD_TECH": "Field technician",
    "MANAGER": "City manager",
    "EMPLOYEE": "Municipal employee",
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
}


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
