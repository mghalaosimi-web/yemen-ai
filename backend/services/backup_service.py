from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.data.database import connect, is_turso_active

BACKUP_TABLES = (
    "task_checkpoints",
    "approval_requests",
    "execution_traces",
    "skill_forge_skills",
    "project_states",
    "personal_facts",
)


def get_storage_health() -> Dict[str, Any]:
    """Report current persistent storage mode (Turso vs SQLite) without leaking credentials."""
    turso = is_turso_active()
    with connect() as conn:
        counts = {}
        for tbl in BACKUP_TABLES:
            try:
                counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            except Exception:
                counts[tbl] = 0
    return {
        "backend": "turso" if turso else "sqlite",
        "persistent_remote": turso,
        "table_counts": counts,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def export_state_backup() -> Dict[str, Any]:
    """Export critical platform state as a checksummed JSON snapshot (excludes secrets & password hashes)."""
    tables_data: Dict[str, List[Dict[str, Any]]] = {}
    with connect() as conn:
        for tbl in BACKUP_TABLES:
            try:
                rows = conn.execute(f"SELECT * FROM {tbl}").fetchall()
                tables_data[tbl] = [dict(r) for r in rows]
            except Exception:
                tables_data[tbl] = []

    canonical = json.dumps(tables_data, sort_keys=True, ensure_ascii=False)
    checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "checksum_sha256": checksum,
        "tables": tables_data,
    }


def restore_state_backup(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Verify checksum and restore critical platform state idempotently."""
    tables_data = snapshot.get("tables")
    expected_checksum = snapshot.get("checksum_sha256", "")
    if not isinstance(tables_data, dict) or not expected_checksum:
        raise ValueError("Invalid backup snapshot format")

    canonical = json.dumps(tables_data, sort_keys=True, ensure_ascii=False)
    actual_checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if actual_checksum != expected_checksum:
        raise ValueError("Backup checksum mismatch")

    restored_counts: Dict[str, int] = {}
    with connect() as conn:
        for tbl in BACKUP_TABLES:
            rows = tables_data.get(tbl) or []
            count = 0
            for row in rows:
                if not isinstance(row, dict) or not row:
                    continue
                cols = list(row.keys())
                placeholders = ", ".join(["?"] * len(cols))
                col_names = ", ".join(cols)
                vals = [row[c] for c in cols]
                conn.execute(
                    f"INSERT OR REPLACE INTO {tbl} ({col_names}) VALUES ({placeholders})",
                    vals,
                )
                count += 1
            restored_counts[tbl] = count
        conn.commit()
    return {"restored": True, "counts": restored_counts, "checksum_sha256": actual_checksum}
