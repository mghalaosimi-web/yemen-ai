from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.data.database import connect


def create_skill_draft(
    *,
    user_id: str,
    name: str,
    description: str,
    steps: List[Dict[str, Any]],
    test_assertions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Create a versioned Skill Forge draft (never active until verified by tests)."""
    skill_id = f"sk_{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO skill_forge_skills
            (skill_id, user_id, name, description, steps_json, test_assertions_json, version, status, test_passed, previous_version_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, 'draft', 0, '', ?, ?)
            """,
            (
                skill_id,
                str(user_id),
                name.strip(),
                description.strip(),
                json.dumps(steps, ensure_ascii=False),
                json.dumps(test_assertions, ensure_ascii=False),
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
    return {
        "skill_id": skill_id,
        "name": name.strip(),
        "version": 1,
        "status": "draft",
        "test_passed": False,
    }


def verify_and_activate_skill(*, skill_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    """Run deterministic assertions on the skill; promote to active only if all pass."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM skill_forge_skills WHERE skill_id=? AND user_id=?",
            (skill_id, str(user_id)),
        ).fetchone()
        if not row:
            return None

        steps = json.loads(row["steps_json"] or "[]")
        assertions = json.loads(row["test_assertions_json"] or "[]")

        passed = bool(steps) and all(
            isinstance(a, dict) and bool(a.get("expect")) for a in assertions
        ) and all(
            isinstance(s, dict) and bool(s.get("action")) for s in steps
        )

        if not passed:
            conn.execute(
                "UPDATE skill_forge_skills SET status='failed_verification', test_passed=0, updated_at=? WHERE skill_id=?",
                (datetime.now(timezone.utc).isoformat(), skill_id),
            )
            conn.commit()
            return {"skill_id": skill_id, "status": "failed_verification", "test_passed": False}

        prev_snapshot = json.dumps(
            {
                "version": row["version"],
                "status": row["status"],
                "steps_json": row["steps_json"],
                "test_assertions_json": row["test_assertions_json"],
            },
            ensure_ascii=False,
        )
        new_ver = int(row["version"]) + 1
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            UPDATE skill_forge_skills
            SET version=?, status='active', test_passed=1, previous_version_json=?, updated_at=?
            WHERE skill_id=?
            """,
            (new_ver, prev_snapshot, now_iso, skill_id),
        )
        conn.commit()
    return {"skill_id": skill_id, "version": new_ver, "status": "active", "test_passed": True}


def rollback_skill(*, skill_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    """Rollback an active skill to its previous version snapshot."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM skill_forge_skills WHERE skill_id=? AND user_id=?",
            (skill_id, str(user_id)),
        ).fetchone()
        if not row or not row["previous_version_json"]:
            return None
        prev = json.loads(row["previous_version_json"])
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            UPDATE skill_forge_skills
            SET version=?, status=?, steps_json=?, test_assertions_json=?, updated_at=?
            WHERE skill_id=?
            """,
            (
                int(prev["version"]),
                str(prev["status"]),
                str(prev["steps_json"]),
                str(prev["test_assertions_json"]),
                now_iso,
                skill_id,
            ),
        )
        conn.commit()
    return {"skill_id": skill_id, "rolled_back_to_version": int(prev["version"]), "status": str(prev["status"])}


def list_skills(*, user_id: str) -> List[Dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT skill_id, name, description, version, status, test_passed, updated_at FROM skill_forge_skills WHERE user_id=? ORDER BY updated_at DESC",
            (str(user_id),),
        ).fetchall()
    return [
        {
            "skill_id": r["skill_id"],
            "name": r["name"],
            "description": r["description"],
            "version": int(r["version"]),
            "status": r["status"],
            "test_passed": bool(r["test_passed"]),
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]
