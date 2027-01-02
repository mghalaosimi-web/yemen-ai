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



def _canonicalize_url(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    parsed = urllib.parse.urlsplit(raw)
    if not parsed.scheme or not parsed.netloc:
        return raw.rstrip("/")
    query_pairs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}
    ]
    clean_query = urllib.parse.urlencode(sorted(query_pairs))
    return urllib.parse.urlunsplit((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path.rstrip("/") or "/",
        clean_query,
        "",
    ))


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
        canonical = _canonicalize_url(url)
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
        evidence_id = None
        with connect() as db:
            existing = db.execute("SELECT source_id, verification_status, lifecycle_status FROM source_registry WHERE source_id=?", (source_id,)).fetchone()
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
        enriched["evidence_id"] = evidence_id
        enriched["verification_status"] = existing["verification_status"] if existing else "unverified"
        enriched["lifecycle_status"] = existing["lifecycle_status"] if existing else "active"
        persisted.append(enriched)
    return persisted

def get_source(source_id: str, actor_id: str, role: str, include_inactive: bool = False) -> dict[str, Any] | None:
    with connect() as db:
      row = db.execute(
          """SELECT * FROM source_registry
             WHERE source_id=?
               AND (?=1 OR lifecycle_status='active')
               AND (access_scope='public' OR owner_id=?)""",
          (source_id, int(include_inactive), actor_id),
      ).fetchone()
    if not row:return None
    item=dict(row); item["metadata"]=json.loads(item.pop("metadata_json") or "{}"); return item

def get_evidence(evidence_id: str, actor_id: str, role: str) -> dict[str, Any] | None:
    with connect() as db:
      row=db.execute("""SELECT e.*,s.title,s.url,s.source_type,s.publisher,s.author,s.published_at,s.verification_status
        FROM evidence_chunks e JOIN source_registry s USING(source_id)
        WHERE evidence_id=? AND s.lifecycle_status='active'
        AND (e.access_scope='public' OR e.owner_id=?)""",(evidence_id,actor_id)).fetchone()
    if not row:return None
    item=dict(row); item["metadata"]=json.loads(item.pop("metadata_json") or "{}"); return item


def verify_source(source_id: str, status: str, actor_id: str, role: str, notes: str = "") -> dict[str, Any]:
    if role not in {"admin", "trainer"}:
        raise PermissionError("only administrators or trainers may verify sources")
    if status not in {"unverified", "verified", "disputed", "rejected"}:
        raise ValueError("invalid verification_status")
    with connect() as db:
        row = db.execute("SELECT * FROM source_registry WHERE source_id=?", (source_id,)).fetchone()
        if not row:
            raise LookupError("source not found")
        if row["access_scope"] != "public" and row["owner_id"] != actor_id:
            raise PermissionError("source access denied")
        now = _now()
        db.execute(
            "UPDATE source_registry SET verification_status=?, updated_at=? WHERE source_id=?",
            (status, now, source_id),
        )
        db.execute(
            "INSERT INTO source_audit_events VALUES (?,?,?,?,?,?)",
            ("evt_" + uuid.uuid4().hex, actor_id, "source_verification_updated", source_id,
             json.dumps({"status": status, "notes": notes[:300]}, ensure_ascii=False), now),
        )
    return {"source_id": source_id, "verification_status": status, "updated_at": now}


def set_lifecycle_status(source_id: str, lifecycle_status: str, actor_id: str, role: str, reason: str = "") -> dict[str, Any]:
    if lifecycle_status not in {"active", "quarantined", "archived"}:
        raise ValueError("invalid lifecycle_status")
    with connect() as db:
        row = db.execute("SELECT * FROM source_registry WHERE source_id=?", (source_id,)).fetchone()
        if not row:
            raise LookupError("source not found")
        if row["access_scope"] == "public" and role not in {"admin", "trainer"}:
            raise PermissionError("only administrators or trainers may change shared source lifecycle")
        if row["access_scope"] != "public" and row["owner_id"] != actor_id:
            raise PermissionError("source access denied")
        now = _now()
        db.execute(
            "UPDATE source_registry SET lifecycle_status=?, updated_at=? WHERE source_id=?",
            (lifecycle_status, now, source_id),
        )
        db.execute(
            "INSERT INTO source_audit_events VALUES (?,?,?,?,?,?)",
            ("evt_" + uuid.uuid4().hex, actor_id, f"source_{lifecycle_status}", source_id,
             json.dumps({"reason": reason[:300]}, ensure_ascii=False), now),
        )
    return {"source_id": source_id, "lifecycle_status": lifecycle_status, "updated_at": now}


def refresh_source(source_id: str, actor_id: str, role: str) -> dict[str, Any]:
    if role not in {"admin", "trainer"}:
        raise PermissionError("only administrators or trainers may refresh sources")
    with connect() as db:
        row = db.execute("SELECT * FROM source_registry WHERE source_id=?", (source_id,)).fetchone()
        if not row:
            raise LookupError("source not found")
        if row["access_scope"] != "public" and row["owner_id"] != actor_id:
            raise PermissionError("source access denied")
        url = str(row["url"] or "").strip()
        if not url:
            raise ValueError("source has no URL to refresh")
    from backend.services.external_research import _fetch_url_text
    fetched = _fetch_url_text(url)
    if not fetched or not fetched.get("snippet"):
        raise ValueError("failed to fetch refreshed source content")
    snippet = str(fetched["snippet"])[:30000]
    new_hash = hashlib.sha256(snippet.encode("utf-8")).hexdigest()
    changed = new_hash != str(row["content_hash"] or "")
    now = _now()
    evidence_id = "ev_" + hashlib.sha256((source_id + ":" + new_hash).encode("utf-8")).hexdigest()[:24]
    with connect() as db:
        max_idx_row = db.execute("SELECT COALESCE(MAX(chunk_index), -1) AS m FROM evidence_chunks WHERE source_id=?", (source_id,)).fetchone()
        next_idx = int(max_idx_row["m"]) + 1 if changed else 0
        if changed:
            db.execute("""INSERT OR IGNORE INTO evidence_chunks
                (evidence_id,source_id,chunk_index,content,content_hash,extraction_method,retrieved_at,
                 owner_id,access_scope,metadata_json)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (evidence_id, source_id, next_idx, snippet, new_hash, "refresh_fetch", now,
                 row["owner_id"], row["access_scope"], json.dumps({"refreshed": True}, ensure_ascii=False)))
        db.execute(
            "UPDATE source_registry SET content_hash=?, fetched_at=?, updated_at=? WHERE source_id=?",
            (new_hash, now, now, source_id),
        )
        db.execute(
            "INSERT INTO source_audit_events VALUES (?,?,?,?,?,?)",
            ("evt_" + uuid.uuid4().hex, actor_id, "source_refreshed", source_id,
             json.dumps({"changed": changed, "content_hash": new_hash}, ensure_ascii=False), now),
        )
    return {"source_id": source_id, "refreshed": True, "changed": changed, "evidence_id": evidence_id, "content_hash": new_hash}


def list_audit_events(source_id: str, actor_id: str, role: str, limit: int = 50) -> list[dict[str, Any]]:
    src = get_source(source_id, actor_id, role, include_inactive=True)
    if not src:
        raise LookupError("source not found")
    if src["access_scope"] == "public" and role not in {"admin", "trainer"}:
        raise PermissionError("only administrators or trainers may view shared source audit logs")
    with connect() as db:
        rows = db.execute(
            "SELECT event_id, actor_id, action, source_id, details_json, created_at FROM source_audit_events WHERE source_id=? ORDER BY created_at DESC LIMIT ?",
            (source_id, max(1, min(int(limit), 200))),
        ).fetchall()
    return [
        {
            "event_id": r["event_id"],
            "actor_id": r["actor_id"],
            "action": r["action"],
            "source_id": r["source_id"],
            "details": json.loads(r["details_json"] or "{}"),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def submit_citation_feedback(evidence_id: str, reason: str, actor_id: str, answer_id: str = "") -> dict[str, Any]:
    reason_clean = str(reason or "").strip()
    if not reason_clean:
        raise ValueError("feedback reason is required")
    feedback_id = "fb_" + uuid.uuid4().hex
    now = _now()
    with connect() as db:
        ev = db.execute("SELECT source_id, access_scope, owner_id FROM evidence_chunks WHERE evidence_id=?", (evidence_id,)).fetchone()
        if not ev or (ev["access_scope"] != "public" and ev["owner_id"] != actor_id):
            raise LookupError("evidence not found")
        db.execute(
            "INSERT INTO citation_feedback VALUES (?,?,?,?,?,?)",
            (feedback_id, actor_id, str(answer_id or "")[:120], evidence_id, reason_clean[:1000], now),
        )
        db.execute(
            "INSERT INTO source_audit_events VALUES (?,?,?,?,?,?)",
            ("evt_" + uuid.uuid4().hex, actor_id, "citation_feedback_submitted", ev["source_id"],
             json.dumps({"evidence_id": evidence_id, "reason": reason_clean[:200]}, ensure_ascii=False), now),
        )
    return {"feedback_id": feedback_id, "evidence_id": evidence_id, "created_at": now}


def analyze_source_freshness_and_conflicts(
    source_id: str, actor_id: str, role: str, stale_after_days: int = 30
) -> dict[str, Any]:
    src = get_source(source_id, actor_id, role, include_inactive=True)
    if not src:
        raise LookupError("source not found")
    ref_ts = src.get("fetched_at") or src.get("updated_at") or src.get("discovered_at") or ""
    age_days: float | None = None
    freshness_status = "unknown"
    if ref_ts:
        try:
            dt = datetime.fromisoformat(ref_ts.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age_days = round((datetime.now(timezone.utc) - dt).total_seconds() / 86400.0, 2)
            if age_days <= max(1, stale_after_days // 3):
                freshness_status = "fresh"
            elif age_days <= stale_after_days:
                freshness_status = "aging"
            else:
                freshness_status = "stale"
        except Exception:
            freshness_status = "unknown"

    with connect() as db:
        hashes = db.execute(
            "SELECT DISTINCT content_hash FROM evidence_chunks WHERE source_id=? AND content_hash <> ''",
            (source_id,),
        ).fetchall()
        sibling_hashes = []
        if src.get("canonical_url"):
            sibling_hashes = db.execute(
                "SELECT DISTINCT content_hash FROM source_registry WHERE canonical_url=? AND content_hash <> ''",
                (src["canonical_url"],),
            ).fetchall()
    distinct_hashes = sorted({r["content_hash"] for r in hashes} | {r["content_hash"] for r in sibling_hashes})
    return {
        "source_id": source_id,
        "freshness_status": freshness_status,
        "age_days": age_days,
        "stale_after_days": stale_after_days,
        "version_count": len(distinct_hashes),
        "has_conflict": len(distinct_hashes) > 1,
        "distinct_hashes": distinct_hashes,
        "verification_status": src.get("verification_status", "unverified"),
        "lifecycle_status": src.get("lifecycle_status", "active"),
    }


def compute_source_trust_score(source: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """Compute a dynamic, evidence-based trust score in [0.0, 1.0] for a source."""
    ref_now = now or datetime.now(timezone.utc)
    source_type = str(source.get("source_type") or "web").strip().lower()
    publisher = str(source.get("publisher") or "").strip().lower()

    authority_map = {
        "official_docs": 0.42,
        "standards": 0.42,
        "government": 0.40,
        "academic": 0.40,
        "arxiv": 0.36,
        "openalex": 0.36,
        "crossref": 0.36,
        "wikipedia": 0.28,
        "news": 0.24,
        "web": 0.18,
    }
    authority_score = authority_map.get(source_type, 0.16)
    if any(k in publisher for k in ("nist", "owasp", "mitre", "cisa", "rfc", "python", "fastapi", "ieee", "acm")):
        authority_score = max(authority_score, 0.42)

    recency_score = 0.06
    ts_raw = str(source.get("updated_at") or source.get("published_at") or source.get("fetched_at") or "").strip()
    if ts_raw:
        try:
            dt_val = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            if dt_val.tzinfo is None:
                dt_val = dt_val.replace(tzinfo=timezone.utc)
            age_days = max(0.0, (ref_now - dt_val).total_seconds() / 86400.0)
            if age_days <= 30:
                recency_score = 0.25
            elif age_days <= 180:
                recency_score = 0.20
            elif age_days <= 365:
                recency_score = 0.14
            elif age_days <= 1095:
                recency_score = 0.08
            else:
                recency_score = 0.04
        except ValueError:
            recency_score = 0.06

    ver_status = str(source.get("verification_status") or "unverified").strip().lower()
    ver_score = {"verified": 0.20, "pending": 0.08}.get(ver_status, 0.0)
    cross_count = int(source.get("cross_verified_count") or 0)
    cross_bonus = min(0.08, max(0, cross_count) * 0.04)

    inspected = bool(source.get("content_inspected")) or bool(str(source.get("content_hash") or "").strip())
    inspected_bonus = 0.05 if inspected else 0.0

    total = round(min(1.0, max(0.0, authority_score + recency_score + ver_score + cross_bonus + inspected_bonus)), 4)
    return {
        "trust_score": total,
        "components": {
            "authority": round(authority_score, 4),
            "recency": round(recency_score, 4),
            "verification": round(ver_score + cross_bonus, 4),
            "content_inspected": round(inspected_bonus, 4),
        },
    }
