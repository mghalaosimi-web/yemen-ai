#!/usr/bin/env python3
"""Safe online SQLite backup utility using sqlite3.Connection.backup and PRAGMA integrity_check."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = ROOT_DIR / 'data' / 'yemen_ai.db'
DEFAULT_BACKUP_DIR = ROOT_DIR / 'data' / 'backups'


def backup_database(
    db_path: Path = DEFAULT_DB_PATH,
    out_dir: Path = DEFAULT_BACKUP_DIR,
    keep: int = 10,
) -> Path:
    src_path = Path(db_path)
    if not src_path.exists():
        raise FileNotFoundError(f'Source SQLite database not found: {src_path}')

    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(UTC).strftime('%Y%m%d_%H%M%S_%f')
    dest_path = target_dir / f'{src_path.stem}_backup_{timestamp}{src_path.suffix or ".db"}'

    src_conn = sqlite3.connect(str(src_path))
    dst_conn = sqlite3.connect(str(dest_path))
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    verify_conn = sqlite3.connect(str(dest_path))
    try:
        rows = verify_conn.execute('PRAGMA integrity_check;').fetchall()
    finally:
        verify_conn.close()

    if rows != [('ok',)]:
        dest_path.unlink(missing_ok=True)
        raise RuntimeError(f'Backup integrity check failed: {rows}')

    if keep > 0:
        pattern = f'{src_path.stem}_backup_*{src_path.suffix or ".db"}'
        backups = sorted(target_dir.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
        for old_backup in backups[keep:]:
            old_backup.unlink(missing_ok=True)

    return dest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Create and verify a SQLite backup.')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB_PATH, help='Path to source SQLite DB')
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_BACKUP_DIR, help='Directory to store backups')
    parser.add_argument('--keep', type=int, default=10, help='Number of recent backups to retain (0 = unlimited)')
    args = parser.parse_args(argv)

    try:
        dest = backup_database(db_path=args.db, out_dir=args.out_dir, keep=args.keep)
        print(f'Backup created and verified (PRAGMA integrity_check=ok): {dest}')
        return 0
    except Exception as exc:
        print(f'Backup failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
