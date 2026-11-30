
import os
import secrets

from fastapi import Header, HTTPException


SIMULATION_ENABLED = (
    os.getenv("SIMULATION_ENABLED", "false").lower()
    == "true"
)

SIMULATION_API_KEY = os.getenv("SIMULATION_API_KEY")

AGENT_API_KEY = os.getenv("AGENT_API_KEY")


if SIMULATION_ENABLED:

    if not SIMULATION_API_KEY:
        raise RuntimeError(
            "SIMULATION_API_KEY is not configured"
        )

    if SIMULATION_API_KEY == AGENT_API_KEY:
        raise RuntimeError(
            "Simulation and agent keys must be different"
        )


def require_simulation(
    x_simulation_key: str | None = Header(default=None)
):

    if not SIMULATION_ENABLED:

        raise HTTPException(
            status_code=403,
            detail="Simulation mode is disabled"
        )

    if x_simulation_key is None:

        raise HTTPException(
            status_code=401,
            detail="Simulation API key required"
        )

    if not secrets.compare_digest(
        x_simulation_key.encode("utf-8"),
        SIMULATION_API_KEY.encode("utf-8")
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid simulation API key"
        )

    return True
