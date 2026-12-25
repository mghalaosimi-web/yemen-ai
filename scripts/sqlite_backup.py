"""Create and verify an atomic, integrity-checked SQLite backup.

Usage:
    python scripts/sqlite_backup.py
    python scripts/sqlite_backup.py --source data/yemen_ai.db --output backups/yemen_ai.sqlite3
    python scripts/sqlite_backup.py --verify backups/yemen_ai.sqlite3
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import DB_PATH


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_database(source: Path, output: Path) -> tuple[Path, str]:
    source = source.expanduser().resolve()
    output = output.expanduser().resolve()
    if source == output:
        raise ValueError("Backup output must differ from the source database")
    if not source.is_file() or source.stat().st_size == 0:
        raise FileNotFoundError(f"Source database does not exist or is empty: {source}")

    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".tmp", dir=output.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        source_db = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
        backup_db = sqlite3.connect(temporary)
        try:
            source_db.backup(backup_db)
            integrity = backup_db.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise sqlite3.DatabaseError(f"Backup integrity check failed: {integrity!r}")
        finally:
            backup_db.close()
            source_db.close()
        os.chmod(temporary, 0o600)
        checksum = _sha256(temporary)
        checksum_path = output.with_suffix(output.suffix + ".sha256")
        checksum_fd, checksum_name = tempfile.mkstemp(
            prefix=f".{checksum_path.name}.", suffix=".tmp", dir=output.parent
        )
        checksum_tmp = Path(checksum_name)
        try:
            with os.fdopen(checksum_fd, "w", encoding="ascii") as stream:
                stream.write(f"{checksum}  {output.name}\\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(checksum_tmp, 0o600)
            os.replace(temporary, output)
            os.replace(checksum_tmp, checksum_path)
        finally:
            checksum_tmp.unlink(missing_ok=True)
        return output, checksum
    finally:
        temporary.unlink(missing_ok=True)


def verify_backup(backup: Path) -> str:
    backup = backup.expanduser().resolve()
    checksum_path = backup.with_suffix(backup.suffix + ".sha256")
    if not backup.is_file() or not checksum_path.is_file():
        raise FileNotFoundError("Backup database or its .sha256 sidecar is missing")
    expected = checksum_path.read_text(encoding="ascii").split()[0]
    actual = _sha256(backup)
    if not hmac.compare_digest(expected, actual):
        raise ValueError("Backup SHA-256 checksum mismatch")
    connection = sqlite3.connect(f"file:{backup.as_posix()}?mode=ro", uri=True)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
    finally:
        connection.close()
    if not integrity or integrity[0] != "ok":
        raise sqlite3.DatabaseError(f"Backup integrity check failed: {integrity!r}")
    return actual


def restore_database(backup: Path, target: Path, *, overwrite: bool = False) -> tuple[Path, str]:
    backup = backup.expanduser().resolve()
    target = target.expanduser().resolve()
    if backup == target:
        raise ValueError("Restore target must differ from the backup file")
    verify_backup(backup)
    if target.exists() and not overwrite:
        raise FileExistsError(f"Restore target already exists: {target}")

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".restore", dir=target.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    checksum_path = target.with_suffix(target.suffix + ".sha256")
    checksum_tmp: Path | None = None
    try:
        with backup.open("rb") as source, temporary.open("wb") as destination:
            while chunk := source.read(1024 * 1024):
                destination.write(chunk)
            destination.flush()
            os.fsync(destination.fileno())
        connection = sqlite3.connect(f"file:{temporary.as_posix()}?mode=ro", uri=True)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
        finally:
            connection.close()
        if not integrity or integrity[0] != "ok":
            raise sqlite3.DatabaseError(f"Restored database integrity check failed: {integrity!r}")

        os.chmod(temporary, 0o600)
        checksum = _sha256(temporary)
        checksum_fd, checksum_name = tempfile.mkstemp(
            prefix=f".{checksum_path.name}.", suffix=".tmp", dir=target.parent
        )
        checksum_tmp = Path(checksum_name)
        with os.fdopen(checksum_fd, "w", encoding="ascii") as stream:
            stream.write(f"{checksum}  {target.name}\\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(checksum_tmp, 0o600)
        os.replace(temporary, target)
        os.replace(checksum_tmp, checksum_path)
        return target, checksum
    finally:
        temporary.unlink(missing_ok=True)
        if checksum_tmp is not None:
            checksum_tmp.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or verify a Yemen AI SQLite backup.")
    parser.add_argument("--source", type=Path, default=DB_PATH, help="Source SQLite database")
    parser.add_argument("--output", type=Path, help="Backup output path")
    parser.add_argument("--verify", type=Path, help="Verify an existing backup and its checksum")
    parser.add_argument("--restore", type=Path, help="Restore from a verified backup")
    parser.add_argument("--target", type=Path, help="Restore destination database path")
    parser.add_argument("--force", action="store_true", help="Allow replacing an existing restore target")
    args = parser.parse_args()

    if args.verify and args.restore:
        parser.error("--verify and --restore cannot be used together")
    if args.verify:
        digest = verify_backup(args.verify)
        print(f"Backup verified: {args.verify} (sha256={digest})")
        return 0
    if args.restore:
        if not args.target:
            parser.error("--target is required with --restore")
        path, digest = restore_database(args.restore, args.target, overwrite=args.force)
        print(f"Database restored: {path}")
        print(f"SHA-256: {digest}")
        return 0

    output = args.output
    if output is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output = DB_PATH.parent / "backups" / f"yemen_ai_{stamp}.sqlite3"
    path, digest = backup_database(args.source, output)
    print(f"Backup created: {path}")
    print(f"SHA-256: {digest}")
    print(f"Verify with: python scripts/sqlite_backup.py --verify {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
