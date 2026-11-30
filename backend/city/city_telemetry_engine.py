class CityTelemetryEngine:

    def classify(self, telemetry):

        if telemetry.get("malware_detected", 0) > 0:
            return "MALICIOUS_ACTIVITY"

        if telemetry.get("unauthorized_access", 0) > 0:
            return "UNAUTHORIZED_ACCESS"

        if telemetry.get("signal_conflicts", 0) > 0:
            return "INVALID_SIGNAL_STATE"

        if "stream_fps" in telemetry:
            if telemetry["stream_fps"] <= 0:
                return "VIDEO_STREAM_LOST"

        if telemetry.get("service_available", 1) == 0:
            return "SERVICE_TIMEOUT"

        if telemetry.get("sensor_deviation", 0) >= 30:
            return "TELEMETRY_ANOMALY"

        if telemetry.get("network_anomaly", 0) > 0:
            return "UNUSUAL_CONNECTION"

        if (
            telemetry.get("packet_rate", 0) > 1000
            or telemetry.get("failed_connections", 0) >= 10
        ):
            return "UNUSUAL_CONNECTION"

        return "NORMAL_ACTIVITY"
