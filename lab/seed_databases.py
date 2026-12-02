"""
Create the demo databases for the database-recovery lab (PR #14).

The lab agent (agent/run_executor.py) runs a PRIMARY and a BACKUP copy of each
database-backed city system (CAM-001, CAM-002, IOT-002). Each one reads its
data from lab/databases/<asset>/primary.db or backup.db. The databases are
private data (*.db is git-ignored), so this script builds fresh demo copies:

    python -m lab.seed_databases            # create missing databases
    python -m lab.seed_databases --force    # rebuild them from scratch

Then, on Linux (the lab uses fcntl file locks):

    python -m lab.database_sync &           # keeps backup.db in sync
    python -m agent.run_executor --initialize-lab
"""

import argparse
import shutil
import sqlite3

from contextlib import closing
from datetime import datetime, timedelta, timezone

from lab.database_sync import DATABASES


CCTV = {
    "CAM-001": [
        ("CAM-001-A", "Municipal security center, lobby"),
        ("CAM-001-B", "Municipal security center, gate"),
    ],
    "CAM-002": [
        ("CAM-002-A", "Main St / Herzl junction, pole 3 north"),
        ("CAM-002-B", "Main St / Herzl junction, pole 3 south"),
    ],
}

IOT = {
    "IOT-002": [
        ("AQ-01", "pm25", "ug/m3"),
        ("AQ-02", "no2", "ppb"),
        ("AQ-03", "temperature", "C"),
    ],
}


def build_cctv(conn, cameras):

    conn.executescript("""
        CREATE TABLE cameras (
            camera_id TEXT PRIMARY KEY,
            location TEXT NOT NULL,
            status TEXT NOT NULL,
            recording INTEGER NOT NULL
        );
        CREATE TABLE camera_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            camera_id TEXT NOT NULL REFERENCES cameras(camera_id),
            event TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
    """)

    now = datetime.now(timezone.utc)

    for camera_id, location in cameras:
        conn.execute(
            "INSERT INTO cameras VALUES (?, ?, 'ONLINE', 1)",
            (camera_id, location)
        )
        for minutes, event in ((30, "STREAM_STARTED"), (5, "MOTION_DETECTED")):
            conn.execute(
                "INSERT INTO camera_events (camera_id, event, created_at) "
                "VALUES (?, ?, ?)",
                (camera_id, event, (now - timedelta(minutes=minutes)).isoformat())
            )


def build_iot(conn, sensors):

    conn.executescript("""
        CREATE TABLE sensors (
            sensor_id TEXT PRIMARY KEY,
            metric TEXT NOT NULL,
            unit TEXT NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE telemetry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sensor_id TEXT NOT NULL REFERENCES sensors(sensor_id),
            value REAL NOT NULL,
            measured_at TEXT NOT NULL
        );
    """)

    now = datetime.now(timezone.utc)

    for index, (sensor_id, metric, unit) in enumerate(sensors):
        conn.execute(
            "INSERT INTO sensors VALUES (?, ?, ?, 'ONLINE')",
            (sensor_id, metric, unit)
        )
        for minutes in (15, 10, 5):
            conn.execute(
                "INSERT INTO telemetry (sensor_id, value, measured_at) "
                "VALUES (?, ?, ?)",
                (sensor_id, 10.0 + index * 5 + minutes / 10,
                 (now - timedelta(minutes=minutes)).isoformat())
            )


def seed(asset_id, force=False):

    directory = DATABASES / asset_id
    primary = directory / "primary.db"
    backup = directory / "backup.db"

    if force and directory.exists():
        shutil.rmtree(directory)

    directory.mkdir(parents=True, exist_ok=True)

    if primary.exists() and backup.exists():
        print(f"[SKIPPED] {asset_id}: databases already exist")
        return

    for path in (primary, backup):
        path.unlink(missing_ok=True)

    with closing(sqlite3.connect(primary)) as conn:
        with conn:
            if asset_id in CCTV:
                build_cctv(conn, CCTV[asset_id])
            else:
                build_iot(conn, IOT[asset_id])

    # The backup starts as an exact copy; database_sync keeps it current.
    with closing(sqlite3.connect(primary)) as source, \
            closing(sqlite3.connect(backup)) as target:
        source.backup(target)

    print(f"[CREATED] {asset_id}: {primary.name}, {backup.name}")


def main():

    parser = argparse.ArgumentParser(description="Create the lab demo databases")
    parser.add_argument("--force", action="store_true",
                        help="delete and rebuild existing databases")
    args = parser.parse_args()

    for asset_id in (*CCTV, *IOT):
        seed(asset_id, force=args.force)


if __name__ == "__main__":
    main()
