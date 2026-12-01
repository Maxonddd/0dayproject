"""
TEMPLATE for recovery role 2 (health checks, monitoring, success metrics).

    SENTINEL_HEALTH_CHECKER=backend.integration.examples.example_health_checker:ExampleHealthChecker

Add real probes here (ping, HTTP check, stream fps...). Results are served at
GET /integration/health.
"""

from backend.integration.plugins import BuiltInHealthChecker


class ExampleHealthChecker(BuiltInHealthChecker):

    name = "example:with_probe"

    def check(self, engine):
        results = super().check(engine)
        for r in results:
            # Replace with a real probe, e.g. requests.get(f"http://{host}/health")
            r.checks["probe_ok"] = r.available
            if not r.available:
                r.notes = "probe failed: service unreachable"
        return results
