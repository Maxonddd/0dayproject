import json
import socket
import subprocess
import sys
import time
import requests

from pathlib import Path


class ServiceController:

    def __init__(self, asset_id="IT-001"):

        self.root = Path(__file__).resolve().parents[1]
        self.asset_id = asset_id

        self.service_path = (
            self.root / "lab" / "municipal_service.py"
        )

        catalog_path = (
            self.root / "lab" / "service_catalog.json"
        )

        catalog = json.loads(catalog_path.read_text())

        if asset_id not in catalog:
            raise ValueError(f"Unknown asset: {asset_id}")

        self.config = catalog[asset_id]

        self.host = "127.0.0.1"

        self.ports = {
            "PRIMARY": self.config["primary_port"],
            "BACKUP": self.config["backup_port"]
        }

        self.processes = {
            "PRIMARY": None,
            "BACKUP": None
        }

        self.db_directory = (
            self.root / "lab" / "databases" / asset_id
        )

        self.session = requests.Session()
        self.session.trust_env = False

    def validate_role(self, role):

        if role not in self.ports:
            raise ValueError("Unknown service role")

    def port_open(self, role):

        self.validate_role(role)

        with socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        ) as sock:

            sock.settimeout(2)

            return sock.connect_ex(
                (self.host, self.ports[role])
            ) == 0

    def check_health(self, role):

        self.validate_role(role)

        try:

            response = self.session.get(
                f"http://{self.host}:{self.ports[role]}/health",
                timeout=2,
                allow_redirects=False
            )

            if response.status_code != 200:
                return False

            data = response.json()

            return (
                data.get("asset_id") == self.asset_id
                and data.get("role") == role
                and data.get("status") == "HEALTHY"
            )

        except (requests.RequestException, ValueError):

            return False

    def check_database(self, role):

        self.validate_role(role)

        db_path = (
            self.db_directory / f"{role.lower()}.db"
        )

        if not db_path.is_file():
            return False

        try:

            response = self.session.get(
                f"http://{self.host}:{self.ports[role]}/data",
                timeout=3,
                allow_redirects=False
            )

            if response.status_code != 200:
                return False

            data = response.json()

            return (
                data.get("asset_id") == self.asset_id
                and data.get("role") == role
            )

        except (requests.RequestException, ValueError):

            return False

    def start_service(self, role):

        self.validate_role(role)

        process = self.processes[role]

        if process is not None and process.poll() is None:
            return self.check_health(role)

        if self.port_open(role):

            raise RuntimeError(
                f"{self.asset_id} {role}: "
                "Port occupied outside agent control"
            )

        process = subprocess.Popen([
            sys.executable,
            str(self.service_path),
            "--asset-id",
            self.asset_id,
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

        return not self.port_open(role)

    def get_status(self):

        return {
            "asset_id": self.asset_id,
            "primary_healthy": self.check_health("PRIMARY"),
            "backup_healthy": self.check_health("BACKUP")
        }

    def shutdown(self):

        for role in self.ports:

            if self.processes[role] is not None:
                self.stop_service(role)

        self.session.close()
