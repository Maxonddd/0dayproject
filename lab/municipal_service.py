import argparse
import sqlite3
import json

from pathlib import Path
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer


CATALOG_PATH = Path(__file__).resolve().parent / "service_catalog.json"


class MunicipalService(BaseHTTPRequestHandler):

    def send_json(self, status_code, payload):

        body = json.dumps(payload).encode("utf-8")

        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        self.wfile.write(body)

    def do_GET(self):

        config = self.server.asset_config

        if self.path == "/health":

            self.send_json(200, {
                "asset_id": self.server.asset_id,
                "role": self.server.service_role,
                "status": "HEALTHY",
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat()
            })



        elif self.path == "/data":

            db_path = (
                Path(__file__).resolve().parent
                / "databases"
                / self.server.asset_id
                / f"{self.server.service_role.lower()}.db"
            )

            if not db_path.is_file():
                self.send_json(503, {
                    "error": "Database unavailable"
                })
                return

            schemas = {
                "CCTV": ["cameras", "camera_events"],
                "IOT": ["sensors", "telemetry"]
            }

            asset_type = config["asset_type"]
            tables = schemas.get(asset_type)

            if tables is None:
                self.send_json(501, {
                    "error": "Unsupported asset type"
                })
                return

            try:
                from contextlib import closing

                with closing(sqlite3.connect(
                    db_path.as_uri() + "?mode=ro",
                    uri=True
                )) as conn:

                    conn.row_factory = sqlite3.Row
                    conn.execute("BEGIN")

                    payload = {
                        "asset_id": self.server.asset_id,
                        "role": self.server.service_role
                    }

                    for table in tables:
                        key = (
                            "events"
                            if table == "camera_events"
                            else table
                        )

                        payload[key] = [
                            dict(row) for row in
                            conn.execute(f"SELECT * FROM {table}")
                        ]

                self.send_json(200, payload)

            except sqlite3.Error:
                self.send_json(503, {
                    "error": "Database query failed"
                })

        elif self.path == "/service":

            self.send_json(200, {
                "asset_id": self.server.asset_id,
                "service": config["name"],
                "asset_type": config["asset_type"],
                "role": self.server.service_role,
                "status": "OPERATIONAL",
                "criticality": config["criticality"],
                "dependencies": config["dependencies"],
                "connected_systems": (
                    ["TRAFFIC", "CCTV", "IOT", "WATER"]
                    if self.server.asset_id == "IT-001"
                    else []
                )
            })

        else:

            self.send_json(404, {
                "error": "Endpoint not found"
            })


def main():

    catalog = json.loads(CATALOG_PATH.read_text())

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--asset-id",
        choices=list(catalog),
        default="IT-001"
    )

    parser.add_argument(
        "--role",
        choices=["PRIMARY", "BACKUP"],
        required=True
    )

    parser.add_argument(
        "--port",
        type=int
    )

    args = parser.parse_args()

    config = catalog[args.asset_id]

    port_key = (
        "primary_port"
        if args.role == "PRIMARY"
        else "backup_port"
    )

    expected_port = config[port_key]

    if args.port is not None and args.port != expected_port:
        parser.error("Invalid port for asset and role")

    server = ThreadingHTTPServer(
        ("127.0.0.1", expected_port),
        MunicipalService
    )

    server.asset_id = args.asset_id
    server.asset_config = config
    server.service_role = args.role

    print("=" * 45)
    print("SENTINELFLOW MUNICIPAL SERVICE")
    print("Asset:", args.asset_id)
    print("Service:", config["name"])
    print("Role:", args.role)
    print("Port:", expected_port)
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