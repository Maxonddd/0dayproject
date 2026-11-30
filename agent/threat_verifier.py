import hashlib
import socket
import requests

from pathlib import Path
from datetime import datetime, timezone


class ThreatVerifier:

    def __init__(self):

        self.root = Path(__file__).resolve().parents[1]

        self.service_path = (
            self.root / "lab" / "municipal_service.py"
        )

        self.baseline_path = (
            self.root / "lab" / "integrity.sha256"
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
                ("127.0.0.1", 9001),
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
                "http://127.0.0.1:9002/health",
                timeout=2,
                allow_redirects=False
            )

            if response.status_code != 200:
                return False

            data = response.json()

            return (
                isinstance(data, dict)
                and data.get("asset_id") == "IT-001"
                and data.get("role") == "BACKUP"
                and data.get("status") == "HEALTHY"
            )

        except (requests.RequestException, ValueError):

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

        return {
            "asset_id": "IT-001",
            "action": "VERIFY_THREAT_REMOVAL",
            "verification_scope": "LAB",
            "success": all(checks.values()),
            "checks": checks,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat()
        }