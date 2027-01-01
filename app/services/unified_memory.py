"""Unified tenant-isolated User Memory & Google Drive appDataFolder Snapshot."""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
from pathlib import Path
from typing import Any

from app.services.animation_studio import (
    get_studio_overview,
    list_animation_skills,
    list_projects,
)
from app.services.github_workspace import get_github_status

logger = logging.getLogger(__name__)
_MEM_PATH = Path(os.getenv("YEMEN_AI_UNIFIED_MEMORY", "data/unified_memory.json"))


def _load_mem() -> dict[str, Any]:
    if _MEM_PATH.exists():
        try:
            data = json.loads(_MEM_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed loading unified memory: %s", exc)
    return {}


def _save_mem(data: dict[str, Any]) -> None:
    _MEM_PATH.parent.mkdir(parents=True, exist_ok=True)
    _MEM_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def build_memory_snapshot(actor_id: str) -> dict[str, Any]:
    store = _load_mem()
    user_mem = store.get(actor_id, {})
    return {
        "schema": "yemen-ai.unified-memory.v1",
        "actor_id": actor_id,
        "updated_at": dt.datetime.now(dt.UTC).isoformat(),
        "preferences": user_mem.get("preferences", {"lang": "ar", "theme": "dark"}),
        "notes": user_mem.get("notes", []),
        "github": {
            "connected": get_github_status(actor_id).get("connected", False),
            "default_repo": get_github_status(actor_id).get("default_repo"),
        },
        "animation": {
            "overview": get_studio_overview(),
            "mastered_or_validated": [s["id"] for s in list_animation_skills() if s["status"] != "READY"],
            "projects_count": len(list_projects()),
        },
    }


def save_memory_snapshot(actor_id: str, preferences: dict[str, Any] | None = None, notes: list[str] | None = None) -> dict[str, Any]:
    store = _load_mem()
    prev = store.get(actor_id, {})
    if preferences is not None:
        prev["preferences"] = preferences
    if notes is not None:
        prev["notes"] = [str(n)[:500] for n in notes[:50]]
    prev["updated_at"] = dt.datetime.now(dt.UTC).isoformat()
    store[actor_id] = prev
    _save_mem(store)
    return build_memory_snapshot(actor_id)
