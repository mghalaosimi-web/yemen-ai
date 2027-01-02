from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.data.database import connect


def save_checkpoint(
    *,
    task_id: str,
    user_id: str,
    project_id: str = "",
    step_index: int = 0,
    status: str = "running",
    state: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Persist a Working/Task Memory checkpoint isolated by user_id and project_id."""
    checkpoint_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    state_json = json.dumps(state or {}, ensure_ascii=False)
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO task_checkpoints
            (checkpoint_id, task_id, user_id, project_id, step_index, status, state_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                checkpoint_id,
                str(task_id),
                str(user_id),
                str(project_id or ""),
                int(step_index),
                status,
                state_json,
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
    return {
        "checkpoint_id": checkpoint_id,
        "task_id": str(task_id),
        "user_id": str(user_id),
        "project_id": str(project_id or ""),
        "step_index": int(step_index),
        "status": status,
        "state": state or {},
        "updated_at": now_iso,
    }


def load_latest_checkpoint(
    *,
    task_id: str,
    user_id: str,
    project_id: str = "",
) -> Optional[Dict[str, Any]]:
    """Load the latest checkpoint strictly scoped to (task_id, user_id, project_id)."""
    with connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM task_checkpoints
            WHERE task_id=? AND user_id=? AND project_id=?
            ORDER BY step_index DESC, created_at DESC
            LIMIT 1
            """,
            (str(task_id), str(user_id), str(project_id or "")),
        ).fetchone()
    if not row:
        return None
    return {
        "checkpoint_id": row["checkpoint_id"],
        "task_id": row["task_id"],
        "user_id": row["user_id"],
        "project_id": row["project_id"],
        "step_index": int(row["step_index"]),
        "status": row["status"],
        "state": json.loads(row["state_json"] or "{}"),
        "updated_at": row["updated_at"],
    }


def resume_task_from_checkpoint(
    *,
    task_id: str,
    user_id: str,
    project_id: str = "",
) -> Optional[Dict[str, Any]]:
    """Resume an interrupted task from its last saved checkpoint."""
    cp = load_latest_checkpoint(task_id=task_id, user_id=user_id, project_id=project_id)
    if not cp or cp["status"] == "completed":
        return None
    return {
        "resumed": True,
        "task_id": cp["task_id"],
        "next_step_index": cp["step_index"] + 1,
        "last_completed_step": cp["step_index"],
        "state": cp["state"],
        "checkpoint_id": cp["checkpoint_id"],
    }


def list_user_task_checkpoints(
    *,
    user_id: str,
    project_id: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    with connect() as conn:
        if project_id is not None:
            rows = conn.execute(
                """
                SELECT * FROM task_checkpoints
                WHERE user_id=? AND project_id=?
                ORDER BY updated_at DESC LIMIT ?
                """,
                (str(user_id), str(project_id), int(limit)),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM task_checkpoints
                WHERE user_id=?
                ORDER BY updated_at DESC LIMIT ?
                """,
                (str(user_id), int(limit)),
            ).fetchall()
    return [
        {
            "checkpoint_id": r["checkpoint_id"],
            "task_id": r["task_id"],
            "user_id": r["user_id"],
            "project_id": r["project_id"],
            "step_index": int(r["step_index"]),
            "status": r["status"],
            "state": json.loads(r["state_json"] or "{}"),
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]
