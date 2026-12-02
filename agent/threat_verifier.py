import hashlib
import json
import socket
import sqlite3
import requests

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone


class ThreatVerifier:

    DATABASE_ASSETS = {
        "CAM-001",
        "CAM-002",
        "IOT-002"
    }

    def __init__(self, asset_id="IT-001"):

        self.root = Path(__file__).resolve().parents[1]

        self.asset_id = asset_id

        self.service_path = (
            self.root / "lab" / "municipal_service.py"
        )

        self.baseline_path = (
            self.root / "lab" / "integrity.sha256"
        )

        catalog_path = (
            self.root / "lab" / "service_catalog.json"
        )

        catalog = json.loads(catalog_path.read_text())

        if asset_id not in catalog:
            raise ValueError(f"Unknown asset: {asset_id}")

        self.config = catalog[asset_id]

        self.primary_port = self.config["primary_port"]
        self.backup_port = self.config["backup_port"]

        self.db_directory = (
            self.root / "lab" / "databases" / asset_id
        )

        self.session = requests.Session()
        self.session.trust_env = False

    def verify_integrity(self):

        try:

            expected = (
                self.baseline_path.read_text().strip()
            )

            actual = hashlib.sha256(
                self.service_path.read_bytes()
            ).hexdigest()

            return actual == expected

        except OSError:

            return False

    def verify_primary_offline(self):

        try:

            with socket.create_connection(
                ("127.0.0.1", self.primary_port),
                timeout=2
            ):

                return False

        except ConnectionRefusedError:

            return True

        except OSError:

            return False

    def verify_backup(self):

        try:

            response = self.session.get(
                f"http://127.0.0.1:{self.backup_port}/health",
                timeout=2,
                allow_redirects=False
            )

            if response.status_code != 200:
                return False

            data = response.json()

            return (
                isinstance(data, dict)
                and data.get("asset_id") == self.asset_id
                and data.get("role") == "BACKUP"
                and data.get("status") == "HEALTHY"
            )

        except (requests.RequestException, ValueError):

            return False

    def verify_backup_database(self):

        db_path = self.db_directory / "backup.db"

        if not db_path.is_file():
            return False

        try:

            with closing(sqlite3.connect(
                db_path.as_uri() + "?mode=ro",
                uri=True,
                timeout=5
            )) as connection:

                integrity = connection.execute(
                    "PRAGMA integrity_check"
                ).fetchall()

                if integrity != [("ok",)]:
                    return False

            response = self.session.get(
                f"http://127.0.0.1:{self.backup_port}/data",
                timeout=3,
                allow_redirects=False
            )

            if response.status_code != 200:
                return False

            data = response.json()

            if not isinstance(data, dict):
                return False

            if data.get("asset_id") != self.asset_id:
                return False

            if data.get("role") != "BACKUP":
                return False

            if self.config["asset_type"] == "CCTV":

                return (
                    isinstance(data.get("cameras"), list)
                    and bool(data["cameras"])
                    and isinstance(data.get("events"), list)
                )

            if self.config["asset_type"] == "IOT":

                return (
                    isinstance(data.get("sensors"), list)
                    and bool(data["sensors"])
                    and isinstance(data.get("telemetry"), list)
                )

            return False

        except (
            sqlite3.Error,
            OSError,
            requests.RequestException,
            ValueError
        ):

            return False

    def verify(self):

        checks = {
            "primary_offline": (
                self.verify_primary_offline()
            ),
            "backup_healthy": (
                self.verify_backup()
            ),
            "integrity_verified": (
                self.verify_integrity()
            )
        }

        if self.asset_id in self.DATABASE_ASSETS:

            checks["backup_database_verified"] = (
                self.verify_backup_database()
            )

        return {
            "asset_id": self.asset_id,
            "action": "VERIFY_THREAT_REMOVAL",
            "verification_scope": "LAB",
            "success": all(checks.values()),
            "checks": checks,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat()
        }

    def close(self):

        self.session.close()
