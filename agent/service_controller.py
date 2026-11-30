import subprocess
import sys
import time
import requests

from pathlib import Path


class ServiceController:

    def __init__(self):

        self.root = Path(__file__).resolve().parents[1]

        self.service_path = (
            self.root / "lab" / "municipal_service.py"
        )

        self.ports = {
            "PRIMARY": 9001,
            "BACKUP": 9002
        }

        self.processes = {
            "PRIMARY": None,
            "BACKUP": None
        }

    def validate_role(self, role):

        if role not in self.ports:
            raise ValueError("Unknown service role")

    def check_health(self, role):

        self.validate_role(role)

        port = self.ports[role]

        try:

            response = requests.get(
                f"http://127.0.0.1:{port}/health",
                timeout=2
            )

            response.raise_for_status()

            data = response.json()

            return (
                data.get("asset_id") == "IT-001"
                and data.get("role") == role
                and data.get("status") == "HEALTHY"
            )

        except (requests.RequestException, ValueError):

            return False

    def start_service(self, role):

        self.validate_role(role)

        process = self.processes[role]

        if process is not None and process.poll() is None:
            return self.check_health(role)

        if self.check_health(role):
            raise RuntimeError(
                "Service already running outside agent control"
            )

        process = subprocess.Popen([
            sys.executable,
            str(self.service_path),
            "--role",
            role,
            "--port",
            str(self.ports[role])
        ])

        self.processes[role] = process

        for _ in range(10):

            if process.poll() is not None:
                return False

            if self.check_health(role):
                return True

            time.sleep(0.5)

        self.stop_service(role)

        return False

    def stop_service(self, role):

        self.validate_role(role)

        process = self.processes[role]

        if process is None:
            return False

        if process.poll() is None:

            process.terminate()

            try:
                process.wait(timeout=5)

            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

        self.processes[role] = None

        return not self.check_health(role)

    def get_status(self):

        return {
            "asset_id": "IT-001",
            "primary_healthy": self.check_health("PRIMARY"),
            "backup_healthy": self.check_health("BACKUP")
        }

    def shutdown(self):

        for role in self.ports:

            if self.processes[role] is not None:
                self.stop_service(role)