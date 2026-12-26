from __future__ import annotations
import hashlib
import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from .embeddings import embed_text, cosine


def _content_fingerprint(text: str) -> str:
    return hashlib.sha256(text.strip().encode('utf-8')).hexdigest()


def _fts5_match_query(query: str) -> str:
    tokens = [t for t in re.findall(r'[\w\u0600-\u06FF]+', str(query or '')) if t]
    if not tokens:
        return ''
    return ' OR '.join(f'"{t}"' for t in tokens[:24])


class SqliteVectorStore:
    """WAL-mode SQLite vector store compatible with JsonVectorStore interface, with optional FTS5 lexical index."""

    def __init__(self, path: str = "data/vector_store.db"):
        self.path = str(path)
        self.lock = threading.Lock()
        self.fts_enabled = False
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
            try:
                c.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS vectors_fts USING fts5(
                        content_fp UNINDEXED,
                        text,
                        tokenize='unicode61'
                    )
                    """
                )
                c.execute(
                    """
                    INSERT INTO vectors_fts(content_fp, text)
                    SELECT v.content_fp, v.text FROM vectors v
                    WHERE NOT EXISTS (
                        SELECT 1 FROM vectors_fts f WHERE f.content_fp = v.content_fp
                    )
                    """
                )
                self.fts_enabled = True
            except sqlite3.OperationalError:
                self.fts_enabled = False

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
                if self.fts_enabled:
                    try:
                        c.execute(
                            "INSERT INTO vectors_fts(content_fp, text) VALUES (?, ?)",
                            (fp, cleaned),
                        )
                    except sqlite3.OperationalError:
                        pass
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

    def lexical_search(self, query: str, limit: int = 10, items: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
        pool = items if items is not None else self.items
        if not pool:
            return []
        by_fp = {it.get("content_fp"): it for it in pool if it.get("content_fp")}
        fts_query = _fts5_match_query(query)
        if self.fts_enabled and fts_query:
            try:
                fetch_limit = max(limit * 4, 40) if items is not None else limit
                with self._connect() as c:
                    rows = c.execute(
                        """
                        SELECT content_fp, bm25(vectors_fts) AS bm25_score
                        FROM vectors_fts
                        WHERE vectors_fts MATCH ?
                        ORDER BY bm25_score
                        LIMIT ?
                        """,
                        (fts_query, fetch_limit),
                    ).fetchall()
                results: List[Dict[str, Any]] = []
                for row in rows:
                    item = by_fp.get(row["content_fp"])
                    if item is None:
                        continue
                    abs_bm25 = max(0.0, -float(row["bm25_score"]))
                    norm_score = round(abs_bm25 / (1.0 + abs_bm25), 4) if abs_bm25 > 0 else 0.1
                    results.append({**item, "score": norm_score, "lexical_score": norm_score})
                    if len(results) >= limit:
                        break
                return results
            except sqlite3.OperationalError:
                pass

        # Safe fallback when FTS5 is unavailable or query cannot use FTS5
        q_tokens = set(re.findall(r'[\w\u0600-\u06FF]+', str(query or '').lower()))
        if not q_tokens:
            return []
        fallback_hits: List[Dict[str, Any]] = []
        for item in pool:
            d_tokens = set(re.findall(r'[\w\u0600-\u06FF]+', str(item.get("text", "")).lower()))
            overlap = len(q_tokens & d_tokens)
            if overlap > 0:
                score = round(overlap / len(q_tokens), 4)
                fallback_hits.append({**item, "score": score, "lexical_score": score})
        fallback_hits.sort(key=lambda x: x["score"], reverse=True)
        return fallback_hits[:limit]

    def remove_where(self, predicate: Callable[[Dict[str, Any]], bool]) -> int:
        with self.lock:
            to_remove = [x["content_fp"] for x in self.items if predicate(x)]
            if not to_remove:
                return 0
            with self._connect() as c:
                c.executemany("DELETE FROM vectors WHERE content_fp = ?", [(fp,) for fp in to_remove])
                if self.fts_enabled:
                    try:
                        c.executemany("DELETE FROM vectors_fts WHERE content_fp = ?", [(fp,) for fp in to_remove])
                    except sqlite3.OperationalError:
                        pass
            removed_set = set(to_remove)
            self.items = [x for x in self.items if x["content_fp"] not in removed_set]
            return len(to_remove)

    def stats(self) -> Dict[str, Any]:
        return {
            "backend": "sqlite_wal",
            "path": self.path,
            "count": len(self.items),
            "fts5_enabled": self.fts_enabled,
        }
