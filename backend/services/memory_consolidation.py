from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from app.data.database import connect


def consolidate_memories(*, user_id: str) -> Dict[str, Any]:
    """Deduplicate repeated session memories and flag conflicting personal facts for user_id only."""
    prefix = f"{user_id}:"
    removed_duplicates = 0
    conflicts_found: List[Dict[str, str]] = []

    with connect() as conn:
        rows = conn.execute(
            "SELECT id, session_id, memory_type, content, importance FROM memories WHERE session_id LIKE ? ORDER BY id ASC",
            (prefix + "%",),
        ).fetchall()

        seen: Dict[tuple, int] = {}
        dup_ids: List[int] = []
        for r in rows:
            key = (str(r["session_id"]), str(r["memory_type"]), str(r["content"]).strip().lower())
            if key in seen:
                dup_ids.append(int(r["id"]))
            else:
                seen[key] = int(r["id"])

        for did in dup_ids:
            conn.execute("DELETE FROM memories WHERE id=?", (did,))
            removed_duplicates += 1

        # Detect conflicting active personal_facts scoped to user's source_id prefix if present
        facts = conn.execute(
            """
            SELECT fact_id, subject, predicate, object, status
            FROM personal_facts
            WHERE status='active' AND (source_id LIKE ? OR source_id='')
            """,
            (prefix + "%",),
        ).fetchall()

        seen_facts: Dict[tuple, str] = {}
        for f in facts:
            k = (str(f["subject"]).lower(), str(f["predicate"]).lower())
            val = str(f["object"]).strip()
            if k in seen_facts and seen_facts[k] != val:
                conflicts_found.append(
                    {
                        "subject": str(f["subject"]),
                        "predicate": str(f["predicate"]),
                        "value_a": seen_facts[k],
                        "value_b": val,
                    }
                )
            else:
                seen_facts[k] = val

        conn.commit()

    return {
        "user_id": user_id,
        "removed_duplicates": removed_duplicates,
        "conflicts_detected": len(conflicts_found),
        "conflicts": conflicts_found,
        "consolidated_at": datetime.now(timezone.utc).isoformat(),
    }
