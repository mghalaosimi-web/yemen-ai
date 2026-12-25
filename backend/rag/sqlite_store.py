from __future__ import annotations
import hashlib
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from .embeddings import embed_text, cosine


def _content_fingerprint(text: str) -> str:
    return hashlib.sha256(text.strip().encode('utf-8')).hexdigest()


class SqliteVectorStore:
    """WAL-mode SQLite vector store compatible with JsonVectorStore interface."""

    def __init__(self, path: str = "data/vector_store.db"):
        self.path = str(path)
        self.lock = threading.Lock()
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self._init_db()
        self.items: List[Dict[str, Any]] = []
        self._load()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS vectors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content_fp TEXT UNIQUE NOT NULL,
                    text TEXT NOT NULL,
                    vector_json TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def _load(self) -> None:
        with self._connect() as c:
            rows = c.execute(
                "SELECT id, content_fp, text, vector_json, metadata_json, created_at FROM vectors ORDER BY id"
            ).fetchall()
        self.items = [
            {
                "id": r["id"],
                "content_fp": r["content_fp"],
                "text": r["text"],
                "vector": json.loads(r["vector_json"]),
                "metadata": json.loads(r["metadata_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def sync_from_disk(self) -> None:
        with self.lock:
            self._load()

    def add(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        cleaned = str(text or "").strip()
        if not cleaned:
            return {"added": False, "reason": "empty"}
        fp = _content_fingerprint(cleaned)
        meta = dict(metadata or {})
        now = datetime.now(timezone.utc).isoformat()
        with self.lock:
            with self._connect() as c:
                existing = c.execute("SELECT id FROM vectors WHERE content_fp = ?", (fp,)).fetchone()
                if existing:
                    return {"added": False, "duplicate": True, "id": existing["id"], "content_fp": fp}
                vec = embed_text(cleaned)
                cur = c.execute(
                    "INSERT INTO vectors(content_fp, text, vector_json, metadata_json, created_at) VALUES (?, ?, ?, ?, ?)",
                    (fp, cleaned, json.dumps(vec), json.dumps(meta, ensure_ascii=False), now),
                )
                item = {
                    "id": cur.lastrowid,
                    "content_fp": fp,
                    "text": cleaned,
                    "vector": vec,
                    "metadata": meta,
                    "created_at": now,
                }
                self.items.append(item)
                return {"added": True, "id": cur.lastrowid, "content_fp": fp}

    def search(self, query: str, limit: int = 5, items: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
        qv = embed_text(query)
        pool = items if items is not None else self.items
        scored = []
        for item in pool:
            score = cosine(qv, item.get("vector", []))
            scored.append({**item, "score": float(score)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:limit]

    def remove_where(self, predicate: Callable[[Dict[str, Any]], bool]) -> int:
        with self.lock:
            to_remove = [x["content_fp"] for x in self.items if predicate(x)]
            if not to_remove:
                return 0
            with self._connect() as c:
                c.executemany("DELETE FROM vectors WHERE content_fp = ?", [(fp,) for fp in to_remove])
            removed_set = set(to_remove)
            self.items = [x for x in self.items if x["content_fp"] not in removed_set]
            return len(to_remove)

    def stats(self) -> Dict[str, Any]:
        return {
            "backend": "sqlite_wal",
            "path": self.path,
            "count": len(self.items),
        }
