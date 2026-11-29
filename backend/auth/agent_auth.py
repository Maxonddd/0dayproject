import os
import secrets

from fastapi import Header, HTTPException


AGENT_API_KEY = os.getenv("AGENT_API_KEY")


if not AGENT_API_KEY:
    raise RuntimeError("AGENT_API_KEY is not configured")


def require_agent(
    x_agent_key: str | None = Header(default=None)
):

    if x_agent_key is None:

        raise HTTPException(
            status_code=401,
            detail="Agent API key required"
        )

    if not secrets.compare_digest(
        x_agent_key.encode("utf-8"),
        AGENT_API_KEY.encode("utf-8")
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid agent API key"
        )

    return True