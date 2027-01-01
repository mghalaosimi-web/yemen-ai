"""Smart GitHub & CVE Watchers with per-user persistence and instant status checks."""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any

from app.services.cyber_tools import fetch_live_cve_and_attack_context
from app.services.github_workspace import list_pull_requests

logger = logging.getLogger(__name__)
_WATCH_PATH = Path(os.getenv("YEMEN_AI_WATCHERS_STATE", "data/smart_watchers.json"))


def _load_watchers() -> dict[str, list[dict[str, Any]]]:
    if _WATCH_PATH.exists():
        try:
            data = json.loads(_WATCH_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed loading watchers: %s", exc)
    return {}


def _save_watchers(data: dict[str, list[dict[str, Any]]]) -> None:
    _WATCH_PATH.parent.mkdir(parents=True, exist_ok=True)
    _WATCH_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def list_user_watchers(actor_id: str) -> list[dict[str, Any]]:
    return list(_load_watchers().get(actor_id, []))


def add_user_watcher(actor_id: str, *, kind: str, target: str) -> dict[str, Any]:
    k = kind if kind in {"github_pr", "cve_alert"} else "cve_alert"
    t = target.strip()
    if not t:
        raise ValueError("Watcher target cannot be empty.")
    store = _load_watchers()
    items = store.get(actor_id, [])
    entry = {
        "id": f"watch-{uuid.uuid4().hex[:8]}",
        "kind": k,
        "target": t,
        "created_at": dt.datetime.now(dt.UTC).isoformat(),
        "last_checked_at": None,
        "last_summary": "جاهز للفحص",
    }
    store[actor_id] = ([entry] + items)[:25]
    _save_watchers(store)
    return entry


async def run_watchers_check(actor_id: str) -> list[dict[str, Any]]:
    store = _load_watchers()
    items = store.get(actor_id, [])
    now = dt.datetime.now(dt.UTC).isoformat()
    for w in items:
        try:
            if w["kind"] == "github_pr" and "/" in w["target"]:
                owner, repo = w["target"].split("/", 1)
                prs = await list_pull_requests(actor_id, owner.strip(), repo.strip(), state="open")
                w["last_summary"] = f"{len(prs)} open PR(s)"
            else:
                intel = fetch_live_cve_and_attack_context(w["target"])
                w["last_summary"] = f"{len(intel)} advisory match(es)"
        except (ValueError, RuntimeError) as exc:
            w["last_summary"] = f"Check note: {exc}"
        w["last_checked_at"] = now
    store[actor_id] = items
    _save_watchers(store)
    return items
