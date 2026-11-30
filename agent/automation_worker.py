from threading import Lock

from agent.executor_client import ExecutorClient
from agent.action_executor import ActionExecutor
from agent.execution_state import ExecutionState


class AutomationWorker:

    ALLOWED_STEPS = {
        1: "ACTIVATE_BACKUP_AND_ISOLATE",
        2: "VERIFY_STATUS",
            3: "VERIFY_THREAT_REMOVAL",
            4: "RECOVER_ASSET",
            5: "VERIFY_STATUS"
    }

    def __init__(
        self,
        client=None,
        executor=None,
        state=None
    ):

        self.state = (
            state if state is not None
            else ExecutionState()
        )

        self.client = (
            client if client is not None
            else ExecutorClient()
        )

        self.executor = (
            executor if executor is not None
            else ActionExecutor()
        )

        self.lock = Lock()

        self.pending_action = None
        self.pending_result = None

        self.unfinished = self.state.get_unfinished()

        self.halted = bool(self.unfinished)

    def validate_action(self, action):

        if action.get("asset_id") != "IT-001":
            raise ValueError("Unauthorized asset")

        if action.get("status") != "RUNNING":
            raise ValueError("Invalid action status")

        if not action.get("plan_id"):
            raise ValueError("Missing response plan")

        expected = self.ALLOWED_STEPS.get(
            action.get("step_number")
        )

        if expected is None:
            raise ValueError("Unsupported step")

        if expected != action.get("action"):
            raise ValueError("Unauthorized action")

    def run_once(self):

        with self.lock:

            if self.halted:
                raise RuntimeError("Worker is halted")

            try:

                if self.state.get_unfinished():
                    raise RuntimeError(
                        "Unfinished execution detected"
                    )

                action = self.client.claim_action()

                if action is None:
                    return None

                self.pending_action = action

                self.validate_action(action)

                action_id = action["action_id"]

                self.state.record_claim(action)

                self.state.transition(
                    action_id,
                    "CLAIMED",
                    "EXECUTING"
                )

                result = self.executor.execute(
                    asset_id=action["asset_id"],
                    action=action["action"],
                    source=action["source"],
                    incident_id=action["incident_id"]
                )

                self.pending_result = result

                self.state.transition(
                    action_id,
                    "EXECUTING",
                    "RESULT_READY",
                    result
                )

                completed = self.client.complete_action(
                    action,
                    result
                )

                if completed.get("status") not in {
                    "VERIFIED",
                    "FAILED"
                }:
                    raise RuntimeError(
                        "Invalid completion status"
                    )

                self.state.transition(
                    action_id,
                    "RESULT_READY",
                    "REPORTED"
                )

                self.pending_action = None
                self.pending_result = None

                if completed["status"] != "VERIFIED":
                    self.halted = True

                return completed

            except BaseException:

                self.halted = True

                raise

    def close(self):

        with self.lock:

            self.halted = True

            self.client.close()