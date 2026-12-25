"""SQLite-backed source registry and immutable evidence provenance primitives.

This module deliberately reuses the application's existing SQLite database; it creates
no external service and never promotes private user material into shared knowledge.
"""
from __future__ import annotations
import hashlib, json, uuid, urllib.parse
from datetime import datetime, timezone
from typing import Any
from app.data.database import connect

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def ensure_schema() -> None:
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS source_registry (
          source_id TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT DEFAULT '',
          canonical_url TEXT DEFAULT '', source_type TEXT NOT NULL DEFAULT 'web',
          publisher TEXT DEFAULT '', author TEXT DEFAULT '', published_at TEXT DEFAULT '',
          updated_at TEXT DEFAULT '', discovered_at TEXT NOT NULL, fetched_at TEXT DEFAULT '',
          language TEXT DEFAULT '', external_id TEXT DEFAULT '', content_hash TEXT DEFAULT '',
          owner_id TEXT DEFAULT '', access_scope TEXT NOT NULL DEFAULT 'public',
          verification_status TEXT NOT NULL DEFAULT 'unverified',
          lifecycle_status TEXT NOT NULL DEFAULT 'active', license TEXT DEFAULT '',
          metadata_json TEXT NOT NULL DEFAULT '{}'
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_source_canonical_hash
          ON source_registry(canonical_url, content_hash) WHERE canonical_url <> '' AND content_hash <> '';
        CREATE INDEX IF NOT EXISTS idx_source_owner_scope ON source_registry(owner_id, access_scope, lifecycle_status);
        CREATE TABLE IF NOT EXISTS evidence_chunks (
          evidence_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, chunk_index INTEGER NOT NULL,
          content TEXT NOT NULL, content_hash TEXT NOT NULL, page_number INTEGER,
          section_path TEXT DEFAULT '', char_start INTEGER, char_end INTEGER,
          extraction_method TEXT DEFAULT 'text', language TEXT DEFAULT '',
          retrieved_at TEXT NOT NULL, owner_id TEXT DEFAULT '', access_scope TEXT NOT NULL DEFAULT 'public',
          metadata_json TEXT NOT NULL DEFAULT '{}',
          FOREIGN KEY(source_id) REFERENCES source_registry(source_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_evidence_source ON evidence_chunks(source_id, chunk_index);
        CREATE INDEX IF NOT EXISTS idx_evidence_scope ON evidence_chunks(owner_id, access_scope);
        CREATE TABLE IF NOT EXISTS source_audit_events (
          event_id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, action TEXT NOT NULL,
          source_id TEXT DEFAULT '', details_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS citation_feedback (
          feedback_id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, answer_id TEXT DEFAULT '',
          evidence_id TEXT NOT NULL, reason TEXT DEFAULT '', created_at TEXT NOT NULL
        );
        """)

def register_source(data: dict[str, Any], actor_id: str, role: str) -> dict[str, Any]:
    title = str(data.get("title") or "").strip()
    if not title: raise ValueError("title is required")
    scope = str(data.get("access_scope") or "public")
    if scope not in {"public", "private", "session"}: raise ValueError("invalid access_scope")
    if scope == "public" and role not in {"admin", "trainer"}: raise PermissionError("only administrators or trainers may register shared sources")
    url = str(data.get("url") or "").strip()
    canonical = str(data.get("canonical_url") or url).strip()
    source_id = "src_" + uuid.uuid4().hex
    record = {
      "source_id": source_id, "title": title[:300], "url": url[:2048],
      "canonical_url": canonical[:2048], "source_type": str(data.get("source_type") or "web")[:40],
      "publisher": str(data.get("publisher") or "")[:300], "author": str(data.get("author") or "")[:300],
      "published_at": str(data.get("published_at") or "")[:80], "updated_at": str(data.get("updated_at") or "")[:80],
      "discovered_at": _now(), "fetched_at": "", "language": str(data.get("language") or "")[:12],
      "external_id": str(data.get("external_id") or "")[:300], "content_hash": "",
      "owner_id": actor_id if scope != "public" else "", "access_scope": scope,
      "verification_status": "unverified", "lifecycle_status": "active",
      "license": str(data.get("license") or "")[:300], "metadata_json": json.dumps(data.get("metadata") or {}, ensure_ascii=False)
    }
    with connect() as db:
      db.execute("""INSERT INTO source_registry
      (source_id,title,url,canonical_url,source_type,publisher,author,published_at,updated_at,discovered_at,
       fetched_at,language,external_id,content_hash,owner_id,access_scope,verification_status,lifecycle_status,license,metadata_json)
       VALUES (:source_id,:title,:url,:canonical_url,:source_type,:publisher,:author,:published_at,:updated_at,:discovered_at,
       :fetched_at,:language,:external_id,:content_hash,:owner_id,:access_scope,:verification_status,:lifecycle_status,:license,:metadata_json)""", record)
      db.execute("INSERT INTO source_audit_events VALUES (?,?,?,?,?,?)",
        ("evt_"+uuid.uuid4().hex, actor_id, "source_registered", source_id, "{}", _now()))
    return {k:v for k,v in record.items() if k != "metadata_json"} | {"metadata": data.get("metadata") or {}}

def add_evidence(source_id: str, content: str, actor_id: str, role: str, **meta: Any) -> dict[str, Any]:
    text = str(content or "").strip()
    if not text: raise ValueError("evidence content is required")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    with connect() as db:
      src = db.execute("SELECT * FROM source_registry WHERE source_id=? AND lifecycle_status='active'", (source_id,)).fetchone()
      if not src: raise LookupError("source not found")
      if src["access_scope"] == "public" and role not in {"admin", "trainer"}:
        raise PermissionError("only administrators or trainers may add evidence to shared sources")
      if src["access_scope"] != "public" and src["owner_id"] != actor_id:
        raise PermissionError("source access denied")
      evidence_id = "ev_"+hashlib.sha256((source_id + ":" + digest).encode("utf-8")).hexdigest()[:24]
      db.execute("""INSERT OR IGNORE INTO evidence_chunks
        (evidence_id,source_id,chunk_index,content,content_hash,page_number,section_path,char_start,char_end,
         extraction_method,language,retrieved_at,owner_id,access_scope,metadata_json)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (evidence_id, source_id, int(meta.get("chunk_index",0)), text[:30000], digest,
         meta.get("page_number"), str(meta.get("section_path") or "")[:500], meta.get("char_start"),
         meta.get("char_end"), str(meta.get("extraction_method") or "text")[:40],
         str(meta.get("language") or "")[:12], _now(), src["owner_id"], src["access_scope"],
         json.dumps(meta.get("metadata") or {}, ensure_ascii=False)))
      db.execute("UPDATE source_registry SET content_hash=?,fetched_at=? WHERE source_id=?",
                 (digest,_now(),source_id))
    return {"evidence_id":evidence_id,"source_id":source_id,"content_hash":digest,"retrieved_at":_now()}

def list_sources(actor_id: str, role: str, limit: int = 50) -> list[dict[str, Any]]:
    limit = max(1,min(int(limit),100))
    with connect() as db:
      rows=db.execute("""SELECT source_id,title,url,canonical_url,source_type,publisher,author,published_at,
        updated_at,discovered_at,fetched_at,language,external_id,content_hash,access_scope,
        verification_status,lifecycle_status,license,metadata_json FROM source_registry
        WHERE lifecycle_status='active' AND (access_scope='public' OR owner_id=?)
        ORDER BY discovered_at DESC LIMIT ?""",(actor_id,limit)).fetchall()
    out=[]
    for row in rows:
      item=dict(row); item["metadata"]=json.loads(item.pop("metadata_json") or "{}"); out.append(item)
    return out



def persist_discovered_sources(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Persist public connector discoveries and their snippets with stable provenance IDs."""
    persisted = []
    actor = "system:gemini-research"
    for item in items[:6]:
        title = str(item.get("title") or "").strip()[:300]
        url = str(item.get("url") or "").strip()[:2048]
        snippet = str(item.get("snippet") or "").strip()[:30000]
        if not title or not url:
            continue
        parsed = urllib.parse.urlsplit(url)
        canonical = urllib.parse.urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), parsed.query, ""))
        source_key = canonical or (str(item.get("source") or "") + ":" + title)
        source_id = "src_" + hashlib.sha256(source_key.encode("utf-8")).hexdigest()[:32]
        digest = hashlib.sha256(snippet.encode("utf-8")).hexdigest() if snippet else ""
        source_name = str(item.get("source") or "external")
        source_type = "academic" if source_name in {"openalex", "arxiv", "crossref"} else ("reference" if source_name.startswith("wikipedia") else "web")
        metadata = {
            "connector": source_name,
            "content_inspected": bool(item.get("content_inspected", False)),
            "connector_selected_by": item.get("connector_selected_by", "Gemini"),
            "retrieved_at": item.get("retrieved_at", _now()),
            **(item.get("metadata") or {}),
        }
        with connect() as db:
            existing = db.execute("SELECT source_id FROM source_registry WHERE source_id=?", (source_id,)).fetchone()
            db.execute("""INSERT OR IGNORE INTO source_registry
                (source_id,title,url,canonical_url,source_type,publisher,author,published_at,discovered_at,fetched_at,content_hash,
                 owner_id,access_scope,verification_status,lifecycle_status,metadata_json)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (source_id,title,url,canonical,source_type,str(item.get("publisher") or "")[:300],
                 str(item.get("author") or "")[:300],str(item.get("published_at") or "")[:80],
                 _now(),_now(),digest,"","public","unverified","active",json.dumps(metadata,ensure_ascii=False)))
            if snippet:
                evidence_id = "ev_" + hashlib.sha256((source_id + ":" + digest).encode("utf-8")).hexdigest()[:24]
                db.execute("""INSERT OR IGNORE INTO evidence_chunks
                    (evidence_id,source_id,chunk_index,content,content_hash,extraction_method,retrieved_at,
                     owner_id,access_scope,metadata_json)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (evidence_id,source_id,0,snippet,digest,"connector_snippet",_now(),"","public",
                     json.dumps(metadata,ensure_ascii=False)))
                db.execute("UPDATE source_registry SET fetched_at=?,content_hash=? WHERE source_id=?",
                           (_now(),digest,source_id))
            if not existing:
                db.execute("INSERT INTO source_audit_events VALUES (?,?,?,?,?,?)",
                           ("evt_"+uuid.uuid4().hex,actor,"source_discovered",source_id,
                            json.dumps({"connector":source_name},ensure_ascii=False),_now()))
        enriched = dict(item)
        enriched["source_id"] = source_id
        enriched["evidence_id"] = evidence_id if snippet else None
        enriched["verification_status"] = "unverified"
        persisted.append(enriched)
    return persisted

def get_source(source_id: str, actor_id: str, role: str) -> dict[str, Any] | None:
    with connect() as db:
      row=db.execute("""SELECT * FROM source_registry WHERE source_id=? AND lifecycle_status='active'
        AND (access_scope='public' OR owner_id=?)""",(source_id,actor_id)).fetchone()
    if not row:return None
    item=dict(row); item["metadata"]=json.loads(item.pop("metadata_json") or "{}"); return item

def get_evidence(evidence_id: str, actor_id: str, role: str) -> dict[str, Any] | None:
    with connect() as db:
      row=db.execute("""SELECT e.*,s.title,s.url,s.source_type,s.publisher,s.author,s.published_at
        FROM evidence_chunks e JOIN source_registry s USING(source_id)
        WHERE evidence_id=? AND s.lifecycle_status='active'
        AND (e.access_scope='public' OR e.owner_id=?)""",(evidence_id,actor_id)).fetchone()
    if not row:return None
    item=dict(row); item["metadata"]=json.loads(item.pop("metadata_json") or "{}"); return item
