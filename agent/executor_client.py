import os
import requests


class ExecutorClient:

    def __init__(self):

        self.base_url = "http://127.0.0.1:8000/executor"

        self.executor_id = "sentinel-executor-01"

        self.api_key = os.getenv("EXECUTOR_API_KEY")

        if not self.api_key:
            raise RuntimeError(
                "EXECUTOR_API_KEY is not configured"
            )

        self.session = requests.Session()
        self.session.trust_env = False

        self.session.headers.update({
            "X-Executor-Key": self.api_key,
            "Content-Type": "application/json"
        })

    def claim_action(self):

        response = self.session.post(
            f"{self.base_url}/claim",
            timeout=10,
            allow_redirects=False
        )

        response.raise_for_status()

        data = response.json()

        if data.get("executor_id") != self.executor_id:
            raise RuntimeError("Executor identity mismatch")

        action = data.get("action")

        if action is None:
            return None

        if action.get("executor_id") != self.executor_id:
            raise RuntimeError("Action ownership mismatch")

        if action.get("asset_id") not in {
            "IT-001",
            "CAM-001",
            "CAM-002",
            "IOT-002"
        }:
            raise RuntimeError("Unauthorized asset")

        if action.get("status") != "RUNNING":
            raise RuntimeError("Invalid action status")

        if not action.get("plan_id"):
            raise RuntimeError("Missing response plan")

        allowed_steps = {
            1: "ACTIVATE_BACKUP_AND_ISOLATE",
            2: "VERIFY_STATUS",
            3: "VERIFY_THREAT_REMOVAL",
            4: "RECOVER_ASSET",
            5: "VERIFY_STATUS"
        }

        if allowed_steps.get(
            action.get("step_number")
        ) != action.get("action"):
            raise RuntimeError("Unauthorized action")

        token = action.get("claim_token")

        if (
            not isinstance(token, str)
            or len(token) != 64
            or any(c not in "0123456789abcdef" for c in token)
        ):
            raise RuntimeError("Invalid claim token")

        return action

    def complete_action(self, action, result):

        payload = {
            "action_id": action["action_id"],
            "claim_token": action["claim_token"],
            "result": result
        }

        response = self.session.post(
            f"{self.base_url}/complete",
            json=payload,
            timeout=10,
            allow_redirects=False
        )

        response.raise_for_status()

        data = response.json()

        if data.get("executor_id") != self.executor_id:
            raise RuntimeError("Executor identity mismatch")

        completed = data.get("action")

        if not isinstance(completed, dict):
            raise RuntimeError("Invalid completion response")

        if completed.get("action_id") != action["action_id"]:
            raise RuntimeError("Action identity mismatch")

        if completed.get("status") not in {
            "VERIFIED",
            "FAILED"
        }:
            raise RuntimeError("Invalid completion status")

        return completed

    def close(self):

        self.session.close()