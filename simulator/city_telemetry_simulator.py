import time

from city_attack_simulator import CityAttackSimulator


class CityTelemetrySimulator(CityAttackSimulator):

    def send_telemetry(
        self,
        asset_id,
        telemetry,
        source_ip=None
    ):

        # Reuses the parent's kept-alive session (with connect retries)
        response = self.session.post(
            self.api_url.replace("/events", "/telemetry"),
            headers=self.headers,
            json={
                "asset_id": asset_id,
                "telemetry": telemetry,
                "source_ip": source_ip
            },
            timeout=(3, 10)
        )

        response.raise_for_status()

        result = response.json()

        event = result["event"]

        print(
            f"{asset_id} | "
            f"{event['event_type']} | "
            f"Risk: {event['risk_score']} | "
            f"Continuity: "
            f"{result['continuity']['continuity_score']}%"
        )


    def coordinated_attack(self):

        scenarios = [

            (
                "IT-001",
                {
                    "packet_rate": 1500,
                    "failed_connections": 12
                },
                "192.0.2.50"
            ),

            (
                "CAM-001",
                {"stream_fps": 0},
                None
            ),

            (
                "IOT-001",
                {
                    "sensor_deviation": 45,
                    "packet_rate": 1300
                },
                "192.0.2.50"
            ),

            (
                "TRF-002",
                {"signal_conflicts": 4},
                "192.0.2.50"
            ),

            (
                "WTR-001",
                {"service_available": 0},
                None
            )
        ]

        for asset_id, telemetry, source_ip in scenarios:

            self.send_telemetry(
                asset_id,
                telemetry,
                source_ip
            )

            time.sleep(3)


    def isolated_fault(self):

        self.send_telemetry(
            "CAM-002",
            {"stream_fps": 0}
        )


    def normal_activity(self):

        for asset_id in [
            "IT-001",
            "TRF-001",
            "TRF-002",
            "CAM-001",
            "CAM-002",
            "IOT-001",
            "IOT-002",
            "WTR-001"
        ]:

            self.send_telemetry(
                asset_id,
                {
                    "packet_rate": 120,
                    "failed_connections": 0,
                    "service_available": 1
                }
            )

            time.sleep(1)


if __name__ == "__main__":

    CityTelemetrySimulator().run()
