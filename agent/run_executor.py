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

            if "--initialize-lab" in sys.argv:

                for port in (9001, 9002):

                    with socket.socket(
                        socket.AF_INET,
                        socket.SOCK_STREAM
                    ) as probe:

                        probe.settimeout(2)

                        try:
                            probe.bind(("127.0.0.1", port))
                        except OSError:
                            raise RuntimeError(
                                f"Lab port {port} unavailable"
                            )

                worker.executor.initialize()

                status = worker.executor.controller.get_status()

                if (
                    status["primary_healthy"] is not True
                    or status["backup_healthy"] is not False
                ):
                    raise RuntimeError("Invalid initial lab state")

                print("[PASS] Primary service healthy")
                print("[PASS] Backup service inactive")

            else:

                print("[BLOCKED] Explicit lab initialization required")
                return 1

            print("[ONLINE] Sentinel Automation Worker")

            print("[READY] Waiting for approved actions")

            run_loop(worker)

            print("[HALTED] Worker stopped")

            return 1

        except KeyboardInterrupt:

            print("\n[STOPPED] Manual shutdown")

            return 0

        except Exception as error:

            print(
                "[HALTED]",
                type(error).__name__
            )

            return 1

        finally:

            worker.close()

            print("[SAFE] Services left unchanged")


if __name__ == "__main__":

    raise SystemExit(main())