import os
import secrets

from fastapi import Header, HTTPException


EXECUTOR_API_KEY = os.getenv("EXECUTOR_API_KEY")


if not EXECUTOR_API_KEY:
    raise RuntimeError(
        "EXECUTOR_API_KEY is not configured"
    )


for key_name in (
    "AGENT_API_KEY",
    "SIMULATION_API_KEY"
):

    other_key = os.getenv(key_name)

    if other_key and secrets.compare_digest(
        EXECUTOR_API_KEY.encode("utf-8"),
        other_key.encode("utf-8")
    ):

        raise RuntimeError(
            "Executor key must be independent"
        )


def require_executor(
    x_executor_key: str | None = Header(default=None)
):

    if not x_executor_key:

        raise HTTPException(
            status_code=401,
            detail="Executor API key required"
        )

    if not secrets.compare_digest(
        x_executor_key.encode("utf-8"),
        EXECUTOR_API_KEY.encode("utf-8")
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid executor API key"
        )

    return True