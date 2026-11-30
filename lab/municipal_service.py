import argparse
import json

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer


class MunicipalService(BaseHTTPRequestHandler):

    def send_json(self, status_code, payload):

        body = json.dumps(payload).encode("utf-8")

        self.send_response(status_code)
        self.send_header(
            "Content-Type",
            "application/json"
        )
        self.send_header(
            "Content-Length",
            str(len(body))
        )
        self.end_headers()

        self.wfile.write(body)

    def do_GET(self):

        if self.path == "/health":

            self.send_json(200, {
                "asset_id": "IT-001",
                "role": self.server.service_role,
                "status": "HEALTHY",
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat()
            })

        elif self.path == "/service":

            self.send_json(200, {
                "asset_id": "IT-001",
                "service": "Municipal Core Server",
                "role": self.server.service_role,
                "status": "OPERATIONAL",
                "connected_systems": [
                    "TRAFFIC",
                    "CCTV",
                    "IOT",
                    "WATER"
                ]
            })

        else:

            self.send_json(404, {
                "error": "Endpoint not found"
            })


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--role",
        choices=["PRIMARY", "BACKUP"],
        required=True
    )

    parser.add_argument(
        "--port",
        type=int,
        required=True
    )

    args = parser.parse_args()

    expected_ports = {
        "PRIMARY": 9001,
        "BACKUP": 9002
    }

    if args.port != expected_ports[args.role]:
        parser.error("Invalid port for service role")

    server = ThreadingHTTPServer(
        ("127.0.0.1", args.port),
        MunicipalService
    )

    server.service_role = args.role

    print("=" * 45)
    print("SENTINELFLOW MUNICIPAL SERVICE")
    print("Asset: IT-001")
    print("Role:", args.role)
    print("Port:", args.port)
    print("Status: ONLINE")
    print("=" * 45, flush=True)

    try:

        server.serve_forever()

    except KeyboardInterrupt:

        print("\nService stopped")

    finally:

        server.server_close()


if __name__ == "__main__":
    main()