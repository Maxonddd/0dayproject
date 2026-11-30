import json

from pathlib import Path


class ScenarioEvidence:

    def __init__(self):

        self.path = (
            Path(__file__).resolve().parent
            / "state"
            / "scenario_evidence.json"
        )

    def verify(self, incident_id):

        try:

            data = json.loads(
                self.path.read_text()
            )

            return (
                isinstance(data, dict)
                and data.get("incident_id") == incident_id
                and data.get("source") == "SIMULATION"
                and data.get("scenario_finished") is True
            )

        except (OSError, ValueError):

            return False