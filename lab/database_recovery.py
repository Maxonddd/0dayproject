import hashlib
import sqlite3
import os

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone

from lab.database_sync import (
    get_directory,
    database_lock
)


def calculate_hash(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def verify_database(path):

    if not path.is_file():
        return False

    try:

        with closing(sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro",
            uri=True
        )) as connection:

            result = connection.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            return result == [("ok",)]

    except (sqlite3.Error, OSError):

        return False


def create_snapshot(asset_id):

    directory = get_directory(asset_id)

    backup = directory / "backup.db"
    snapshot = directory / "recovery.db"
    signature = directory / "recovery.sha256"
    temporary = directory / "recovery.tmp"

    with database_lock(directory):

        if not (directory / "sync.paused").exists():

            raise RuntimeError(
                "Database sync must be paused"
            )

        if snapshot.exists() or signature.exists():

            raise RuntimeError(
                "Recovery snapshot already exists"
            )

        if not verify_database(backup):

            raise RuntimeError(
                "Backup database integrity failed"
            )

        if temporary.exists():

            raise RuntimeError(
                "Unfinished snapshot detected"
            )

        try:

            with closing(sqlite3.connect(
                backup.resolve().as_uri() + "?mode=ro",
                uri=True
            )) as source:

                with closing(sqlite3.connect(
                    temporary
                )) as target:

                    source.backup(target)

            if not verify_database(temporary):

                raise RuntimeError(
                    "Snapshot integrity failed"
                )

            digest = calculate_hash(temporary)

            os.chmod(temporary, 0o400)

            os.replace(temporary, snapshot)

            with signature.open("x") as file:
                file.write(digest + "\n")

            os.chmod(signature, 0o400)

        finally:

            temporary.unlink(missing_ok=True)

    return {
        "asset_id": asset_id,
        "snapshot": str(snapshot),
        "sha256": digest,
        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }


def discard_snapshot(asset_id):
    """Remove the recovery snapshot once the primary is restored."""

    directory = get_directory(asset_id)

    with database_lock(directory):

        for name in ("recovery.db", "recovery.sha256"):
            (directory / name).unlink(missing_ok=True)


def verify_snapshot(asset_id):

    directory = get_directory(asset_id)

    snapshot = directory / "recovery.db"
    signature = directory / "recovery.sha256"

    try:

        if not snapshot.is_file():
            return False

        if not signature.is_file():
            return False

        expected = signature.read_text().strip()

        return (
            calculate_hash(snapshot) == expected
            and verify_database(snapshot)
        )

    except OSError:

        return False



def restore_database(asset_id):

    import shutil
    import uuid

    from agent.threat_verifier import ThreatVerifier

    directory = get_directory(asset_id)

    primary = directory / "primary.db"
    snapshot = directory / "recovery.db"
    signature = directory / "recovery.sha256"
    temporary = directory / "restore.tmp"
    quarantine = directory / "quarantine"

    verifier = ThreatVerifier(asset_id)

    try:

        with database_lock(directory):

            if not (directory / "sync.paused").exists():
                raise RuntimeError("Sync must be paused")

            if not verifier.verify_primary_offline():
                raise RuntimeError("Primary service is active")

            if not verify_snapshot(asset_id):
                raise RuntimeError("Invalid recovery snapshot")

            if not primary.is_file():
                raise RuntimeError("Primary database missing")

            if temporary.exists():
                raise RuntimeError("Unfinished restoration")

            for suffix in ("-wal", "-shm", "-journal"):

                if Path(str(primary) + suffix).exists():
                    raise RuntimeError(
                        "SQLite sidecar detected"
                    )

            quarantine.mkdir(
                exist_ok=True,
                mode=0o700
            )

            evidence = quarantine / (
                "primary_" + uuid.uuid4().hex + ".db"
            )

            original_hash = calculate_hash(primary)

            shutil.copy2(primary, evidence)

            if calculate_hash(evidence) != original_hash:
                raise RuntimeError("Evidence copy failed")

            os.chmod(evidence, 0o400)

            expected = signature.read_text().strip()

            try:

                shutil.copyfile(snapshot, temporary)

                os.chmod(temporary, 0o600)

                if calculate_hash(temporary) != expected:
                    raise RuntimeError("Restoration hash mismatch")

                if not verify_database(temporary):
                    raise RuntimeError("Restoration integrity failed")

                if not verifier.verify_primary_offline():
                    raise RuntimeError("Primary restarted unexpectedly")

                if calculate_hash(primary) != original_hash:
                    raise RuntimeError("Primary changed during restoration")

                os.replace(temporary, primary)

                if not verify_database(primary):
                    raise RuntimeError("Restored database invalid")

                if calculate_hash(primary) != expected:
                    raise RuntimeError("Restored hash mismatch")

            finally:

                temporary.unlink(missing_ok=True)

            return {
                "success": True,
                "asset_id": asset_id,
                "database_restored": True,
                "integrity_verified": True,
                "evidence_path": str(evidence),
                "evidence_sha256": original_hash,
                "restored_sha256": expected,
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat()
            }

    finally:

        verifier.close()
