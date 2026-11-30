
import os
import time
import requests

from log_parser import LogParser


class LogAgent:

    def __init__(self):

        self.parser = LogParser()

        self.mode = os.getenv(
            "AGENT_MODE",
            "REAL"
        ).upper()

        if self.mode == "SIMULATION":

            self.api_url = os.getenv(
                "SENTINEL_API_URL",
                "http://127.0.0.1:8000/simulation/events"
            )

            self.api_key = os.getenv(
                "SIMULATION_API_KEY"
            )

            header_name = "X-Simulation-Key"

        elif self.mode == "REAL":

            self.api_url = os.getenv(
                "SENTINEL_API_URL",
                "http://127.0.0.1:8000/events"
            )

            self.api_key = os.getenv(
                "AGENT_API_KEY"
            )

            header_name = "X-Agent-Key"

        else:

            raise RuntimeError(
                "Invalid AGENT_MODE"
            )

        if not self.api_key:

            raise RuntimeError(
                f"API key missing for mode: {self.mode}"
            )

        self.headers = {
            header_name: self.api_key
        }

        print(f"Agent mode: {self.mode}")

    def send_event(self, event):

        try:

            response = requests.post(
                self.api_url,
                json=event,
                headers=self.headers,
                timeout=5
            )

            response.raise_for_status()

            return response.json()

        except requests.RequestException as error:

            print(f"Error sending event: {error}")

            return None

    def process_line(self, line):

        event = self.parser.parse(line)

        if event is None:
            return None

        return self.send_event(event)

    def monitor_file(self, file_path):

        with open(file_path, "r") as file:

            file.seek(0, 2)

            print(f"Monitoring: {file_path}")

            while True:

                line = file.readline()

                if not line:

                    time.sleep(0.5)
                    continue

                result = self.process_line(line)

                if result is not None:
                    print(result)


if __name__ == "__main__":

    agent = LogAgent()

    log_path = os.getenv("LOG_FILE_PATH")

    if not log_path:

        raise RuntimeError(
            "LOG_FILE_PATH is not configured"
        )

    agent.monitor_file(log_path)
