import os
import json
import tempfile
from datetime import datetime, timezone
import time
import requests
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def make_session():
    """One kept-alive connection for all events, plus retries if a new
    connection fails to open. On Windows, while the dashboard polls the
    server, roughly 1 in 8 brand-new connections can hang on connect;
    reusing the connection avoids that, and the retry covers the rest.
    Only connection failures are retried (the request never reached the
    server), so an event is never sent twice."""

    session = requests.Session()

    retry = Retry(
        total=3,
        connect=3,
        read=0,
        status=0,
        other=0,
        backoff_factor=0.3
    )

    session.mount("http://", HTTPAdapter(max_retries=retry))

    return session


class CityAttackSimulator:

    def __init__(self):

        self.api_url = (
            "http://127.0.0.1:8000/city/simulation/events"
        )

        self.api_key = os.getenv("SIMULATION_API_KEY")

        if not self.api_key:

            env_path = (
                Path(__file__).resolve().parents[1]
                / ".env"
            )

            if env_path.exists():

                for line in env_path.read_text().splitlines():

                    key, separator, value = line.partition("=")

                    if key.strip() == "SIMULATION_API_KEY":

                        self.api_key = value.strip()
                        break

        if not self.api_key:
            raise RuntimeError("Missing SIMULATION_API_KEY")

        self.headers = {
            "X-Simulation-Key": self.api_key
        }

        self.session = make_session()

    def send_event(
        self,
        asset_id,
        event_type,
        details="",
        source_ip=None,
        telemetry=None
    ):

        payload = {
            "asset_id": asset_id,
            "event_type": event_type,
            "details": details,
            "source_ip": source_ip,
            "telemetry": telemetry or {}
        }

        response = self.session.post(
            self.api_url,
            json=payload,
            headers=self.headers,
            timeout=(3, 10),
            allow_redirects=False
        )

        response.raise_for_status()

        result = response.json()

        event = result["event"]

        print(
            f"[{event['risk_level']}] "
            f"{asset_id} | {event_type} | "
            f"Risk: {event['risk_score']}"
        )

        print(
            "Recommendation:",
            result["recommendation"]
        )

        print(
            "Incident:",
            event["incident_id"]
        )

        print("-" * 50)

        return result

    def normal_activity(self):

        print("\n=== NORMAL CITY ACTIVITY ===\n")

        assets = [
            "IT-001",
            "TRF-001",
            "TRF-002",
            "CAM-001",
            "CAM-002",
            "IOT-001",
            "IOT-002",
            "WTR-001"
        ]

        for asset_id in assets:

            self.send_event(
                asset_id=asset_id,
                event_type="NORMAL_ACTIVITY",
                details="Routine system activity",
                telemetry={
                    "packet_rate": 120,
                    "failed_connections": 0
                }
            )

            time.sleep(1)

    def evidence_path(self):

        return (
            Path(__file__).resolve().parents[1]
            / "agent"
            / "state"
            / "scenario_evidence.json"
        )

    def clear_scenario_evidence(self):

        self.evidence_path().unlink(missing_ok=True)

    def publish_scenario_evidence(self, incident_id):

        if not isinstance(incident_id, str) or not incident_id:
            raise ValueError("Missing incident ID")

        path = self.evidence_path()

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700
        )

        evidence = {
            "incident_id": incident_id,
            "asset_id": "IT-001",
            "source": "SIMULATION",
            "scenario_finished": True,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat()
        }

        fd, temporary = tempfile.mkstemp(
            dir=path.parent,
            prefix=".scenario_"
        )

        try:

            with os.fdopen(fd, "w") as file:

                json.dump(evidence, file)

                file.flush()

                os.fsync(file.fileno())

            os.replace(temporary, path)

        finally:

            Path(temporary).unlink(missing_ok=True)

        print("[EVIDENCE] Simulation completed")
        print("[INCIDENT]", incident_id)

    def coordinated_attack(self):

        print("\n=== CITY INCIDENT SIMULATION ===\n")

        self.clear_scenario_evidence()

        initial_result = self.send_event(
            asset_id="IT-001",
            event_type="UNUSUAL_CONNECTION",
            source_ip="192.0.2.50",
            details="Unexpected network activity",
            telemetry={
                "packet_rate": 1500,
                "failed_connections": 12
            }
        )

        time.sleep(3)

        self.send_event(
            asset_id="CAM-001",
            event_type="VIDEO_STREAM_LOST",
            details="Multiple video streams unavailable"
        )

        time.sleep(3)

        self.send_event(
            asset_id="IOT-001",
            event_type="TELEMETRY_ANOMALY",
            source_ip="192.0.2.50",
            details="Unexpected sensor readings",
            telemetry={
                "packet_rate": 1300
            }
        )

        time.sleep(3)

        self.send_event(
            asset_id="TRF-002",
            event_type="INVALID_SIGNAL_STATE",
            source_ip="192.0.2.50",
            details="Unexpected traffic signal state"
        )

        time.sleep(3)

        self.send_event(
            asset_id="WTR-001",
            event_type="SERVICE_TIMEOUT",
            details="Water control service timeout"
        )

        incident_id = initial_result["event"]["incident_id"]

        self.publish_scenario_evidence(incident_id)

        print("\n=== SIMULATION COMPLETE ===")

    def isolated_fault(self):

        print("\n=== ISOLATED SYSTEM FAULT ===\n")

        self.send_event(
            asset_id="CAM-002",
            event_type="VIDEO_STREAM_LOST",
            details="Single camera stopped responding"
        )

    def run(self):

        while True:

            print("\n=== SENTINELFLOW CITY SIMULATOR ===")

            print("1. Normal city activity")
            print("2. Coordinated cyber incident")
            print("3. Isolated system fault")
            print("4. Exit")

            choice = input("\nSelect scenario: ")

            try:

                if choice == "1":
                    self.normal_activity()

                elif choice == "2":
                    self.coordinated_attack()

                elif choice == "3":
                    self.isolated_fault()

                elif choice == "4":
                    break

                else:
                    print("Invalid option")

            except requests.RequestException as error:

                print(f"API error: {error}")


if __name__ == "__main__":

    simulator = CityAttackSimulator()

    simulator.run()