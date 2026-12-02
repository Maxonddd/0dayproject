import fcntl
import sqlite3
import time

from pathlib import Path
from datetime import datetime
from contextlib import closing, contextmanager


BASE = Path(__file__).resolve().parent
DATABASES = BASE / "databases"

SYNC_INTERVAL = 5
LOCK_TIMEOUT = 15


@contextmanager
def database_lock(directory, timeout=LOCK_TIMEOUT):

    lock_path = directory / "sync.lock"

    with open(lock_path, "a") as lock_file:

        deadline = time.monotonic() + timeout

        while True:

            try:

                fcntl.flock(
                    lock_file,
                    fcntl.LOCK_EX | fcntl.LOCK_NB
                )

                break

            except BlockingIOError:

                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"Lock timeout: {directory.name}"
                    )

                time.sleep(0.1)

        try:

            yield

        finally:

            fcntl.flock(
                lock_file,
                fcntl.LOCK_UN
            )


def get_directory(asset_id):

    if asset_id not in {
        "CAM-001",
        "CAM-002",
        "IOT-002"
    }:

        raise ValueError("Unsupported database asset")

    directory = DATABASES / asset_id

    if not directory.is_dir():
        raise FileNotFoundError(directory)

    return directory


def pause_sync(asset_id):

    directory = get_directory(asset_id)

    paused = directory / "sync.paused"

    paused.touch(exist_ok=True)

    with database_lock(directory):

        if not paused.exists():
            raise RuntimeError("Pause marker missing")

    print(
        f"[SYNC PAUSED] {asset_id}",
        flush=True
    )

    return True


def resume_sync(asset_id):

    directory = get_directory(asset_id)

    with database_lock(directory):

        paused = directory / "sync.paused"

        paused.unlink(missing_ok=True)

    print(
        f"[SYNC RESUMED] {asset_id}",
        flush=True
    )

    return True


def is_sync_paused(asset_id):

    directory = get_directory(asset_id)

    with database_lock(directory):

        return (
            directory / "sync.paused"
        ).exists()


def sync_database(directory):

    primary = directory / "primary.db"
    backup = directory / "backup.db"
    paused = directory / "sync.paused"

    with database_lock(directory):

        if paused.exists():

            print(
                f"[PAUSED] {directory.name}",
                flush=True
            )

            return False

        if not primary.is_file() or not backup.is_file():

            print(
                f"[SKIP] {directory.name}: Missing DB",
                flush=True
            )

            return False

        with closing(sqlite3.connect(
            primary.as_uri() + "?mode=ro",
            uri=True,
            timeout=5
        )) as source:

            integrity = source.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            if integrity != [("ok",)]:
                raise RuntimeError("Primary DB corrupted")

            if paused.exists():
                return False

            with closing(sqlite3.connect(
                backup,
                timeout=5
            )) as target:

                source.backup(target)

        print(
            f"[SYNC OK] {directory.name} | {datetime.now()}",
            flush=True
        )

        return True


def main():

    print(
        "[START] SentinelFlow Database Sync",
        flush=True
    )

    try:

        while True:

            for directory in sorted(DATABASES.iterdir()):

                if not directory.is_dir():
                    continue

                try:

                    sync_database(directory)

                except Exception as error:

                    print(
                        f"[SYNC ERROR] {directory.name}: {error}",
                        flush=True
                    )

            time.sleep(SYNC_INTERVAL)

    except KeyboardInterrupt:

        print("[STOP] Database Sync")


if __name__ == "__main__":

    main()
