import os
import time
import fcntl
import sys
import socket

from pathlib import Path

from agent.automation_worker import AutomationWorker


POLL_INTERVAL = 2


def load_environment():

    env_path = (
        Path(__file__).resolve().parents[1]
        / ".env"
    )

    if env_path.exists():

        for line in env_path.read_text().splitlines():

            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if "=" not in line:
                continue

            key, value = line.split("=", 1)

            if key.strip() == "EXECUTOR_API_KEY":

                os.environ.setdefault(
                    key.strip(),
                    value.strip().strip('"').strip("'")
                )


def preflight(executor):

    for asset_id, controller in executor.controllers.items():

        verifier = executor.verifiers[asset_id]

        if not verifier.verify_integrity():
            raise RuntimeError(
                f"{asset_id}: Integrity check failed"
            )

        for role in ("PRIMARY", "BACKUP"):

            if controller.port_open(role):
                raise RuntimeError(
                    f"{asset_id}: {role} port occupied"
                )

        print(f"[PASS] {asset_id}: Preflight completed")


def verify_initial_state(executor):

    for asset_id, controller in executor.controllers.items():

        status = controller.get_status()

        if status["primary_healthy"] is not True:
            raise RuntimeError(
                f"{asset_id}: Primary unhealthy"
            )

        if status["backup_healthy"] is not False:
            raise RuntimeError(
                f"{asset_id}: Backup unexpectedly active"
            )

        if controller.port_open("BACKUP"):
            raise RuntimeError(
                f"{asset_id}: Backup port occupied"
            )

        if asset_id in executor.DATABASE_ASSETS:

            if not controller.check_database("PRIMARY"):
                raise RuntimeError(
                    f"{asset_id}: Database unavailable"
                )

            print(f"[PASS] {asset_id}: Database available")

        print(f"[PASS] {asset_id}: Primary healthy")
        print(f"[PASS] {asset_id}: Backup inactive")


def run_loop(worker, sleep=time.sleep):

    while not worker.halted:

        completed = worker.run_once()

        if completed is not None:

            print(
                "[EXECUTOR]",
                completed["action_id"],
                completed["status"],
                flush=True
            )

        if not worker.halted:
            sleep(POLL_INTERVAL)


def main():

    load_environment()

    state_dir = (
        Path(__file__).resolve().parent / "state"
    )

    state_dir.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700
    )

    lock_path = state_dir / "executor.lock"

    with open(lock_path, "a") as lock_file:

        try:

            fcntl.flock(
                lock_file,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

        except BlockingIOError:

            print("[BLOCKED] Executor already running")
            return 1

        worker = AutomationWorker()

        try:

            if worker.halted:

                print(
                    "[BLOCKED] Unfinished execution detected"
                )

                return 1

            if "--initialize-lab" not in sys.argv:

                print(
                    "[BLOCKED] Explicit lab initialization required"
                )

                return 1

            preflight(worker.executor)

            try:

                worker.executor.initialize()

                verify_initial_state(worker.executor)

            except Exception:

                worker.executor.shutdown()
                raise

            print(
                "[PASS] All managed assets initialized"
            )

            print(
                "[ONLINE] Sentinel Automation Worker"
            )

            print(
                "[READY] Waiting for approved actions"
            )

            run_loop(worker)

            print("[HALTED] Worker stopped")

            return 1

        except KeyboardInterrupt:

            print("\n[STOPPED] Manual shutdown")

            return 0

        except Exception as error:

            print(
                "[HALTED]",
                type(error).__name__,
                str(error)
            )

            return 1

        finally:

            worker.close()

            print("[SAFE] Worker closed")


if __name__ == "__main__":

    raise SystemExit(main())
