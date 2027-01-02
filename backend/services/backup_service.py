from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from app.data.database import connect, is_turso_active

BACKUP_TABLES = (
    "task_checkpoints",
    "approval_requests",
    "execution_traces",
    "skill_forge_skills",
    "project_states",
    "personal_facts",
)

_COUNT_SQL: Dict[str, str] = {
    "task_checkpoints": "SELECT COUNT(*) FROM task_checkpoints",
    "approval_requests": "SELECT COUNT(*) FROM approval_requests",
    "execution_traces": "SELECT COUNT(*) FROM execution_traces",
    "skill_forge_skills": "SELECT COUNT(*) FROM skill_forge_skills",
    "project_states": "SELECT COUNT(*) FROM project_states",
    "personal_facts": "SELECT COUNT(*) FROM personal_facts",
}

_SELECT_SQL: Dict[str, str] = {
    "task_checkpoints": "SELECT * FROM task_checkpoints",
    "approval_requests": "SELECT * FROM approval_requests",
    "execution_traces": "SELECT * FROM execution_traces",
    "skill_forge_skills": "SELECT * FROM skill_forge_skills",
    "project_states": "SELECT * FROM project_states",
    "personal_facts": "SELECT * FROM personal_facts",
}

_RESTORE_SPEC: Dict[str, Tuple[Tuple[str, ...], str]] = {
    "task_checkpoints": (
        ("checkpoint_id", "task_id", "user_id", "project_id", "step_index", "status", "state_json", "created_at", "updated_at"),
        "INSERT OR REPLACE INTO task_checkpoints (checkpoint_id, task_id, user_id, project_id, step_index, status, state_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
    ),
    "approval_requests": (
        ("approval_id", "user_id", "action_type", "target", "payload_summary", "status", "decided_by", "decided_at", "created_at"),
        "INSERT OR REPLACE INTO approval_requests (approval_id, user_id, action_type, target, payload_summary, status, decided_by, decided_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
    ),
    "execution_traces": (
        ("trace_id", "session_id", "ai_mode", "route_selected", "provider", "model", "latency_ms", "claim_grounding_used", "response_critic_used", "fallback_used", "error_summary", "created_at"),
        "INSERT OR REPLACE INTO execution_traces (trace_id, session_id, ai_mode, route_selected, provider, model, latency_ms, claim_grounding_used, response_critic_used, fallback_used, error_summary, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    ),
    "skill_forge_skills": (
        ("skill_id", "user_id", "name", "description", "steps_json", "test_assertions_json", "version", "status", "test_passed", "previous_version_json", "created_at", "updated_at"),
        "INSERT OR REPLACE INTO skill_forge_skills (skill_id, user_id, name, description, steps_json, test_assertions_json, version, status, test_passed, previous_version_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    ),
    "project_states": (
        ("id", "project_id", "name", "description", "current_version", "status", "architecture", "metadata", "updated_at"),
        "INSERT OR REPLACE INTO project_states (id, project_id, name, description, current_version, status, architecture, metadata, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
    ),
    "personal_facts": (
        ("id", "fact_id", "subject", "predicate", "object", "domain", "language", "confidence", "source_id", "source_type", "source_section", "visibility", "status", "created_at", "updated_at", "superseded_by", "version"),
        "INSERT OR REPLACE INTO personal_facts (id, fact_id, subject, predicate, object, domain, language, confidence, source_id, source_type, source_section, visibility, status, created_at, updated_at, superseded_by, version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    ),
}


def get_storage_health() -> Dict[str, Any]:
    """Report current persistent storage mode (Turso vs SQLite) without leaking credentials."""
    turso = is_turso_active()
    with connect() as conn:
        counts = {}
        for tbl in BACKUP_TABLES:
            try:
                counts[tbl] = int(conn.execute(_COUNT_SQL[tbl]).fetchone()[0])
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
                rows = conn.execute(_SELECT_SQL[tbl]).fetchall()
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
            cols, insert_sql = _RESTORE_SPEC[tbl]
            rows = tables_data.get(tbl) or []
            count = 0
            for row in rows:
                if not isinstance(row, dict) or not row:
                    continue
                vals = [row.get(c) for c in cols]
                conn.execute(insert_sql, vals)
                count += 1
            restored_counts[tbl] = count
        conn.commit()
    return {"restored": True, "counts": restored_counts, "checksum_sha256": actual_checksum}
