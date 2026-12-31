"""Read-only digital forensics, IOC extraction, hashing, and chain-of-custody report generator."""
from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Any

_IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b")
_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.I)
_SHA256_RE = re.compile(r"\b[a-f0-9]{64}\b", re.I)
_MD5_RE = re.compile(r"\b[a-f0-9]{32}\b", re.I)
_DOMAIN_RE = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|gov|edu|ye|ru|cn|info|biz|xyz)\b", re.I)
_TS_RE = re.compile(
    r"(?:\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)|"
    r"(?:[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})"
)


def analyze_forensic_artifact(
    content: str,
    *,
    filename: str = "artifact.txt",
    case_label: str = "IR-TRIAGE",
    actor_id: str = "analyst",
) -> dict[str, Any]:
    """Perform read-only hash, IOC, and timeline extraction on an evidence artifact."""
    text = content or ""
    if not text.strip():
        raise ValueError("أدخل محتوى الأثر الرقمي أو السجل للتحليل الجنائي.")

    raw_bytes = text.encode("utf-8", errors="replace")
    sha256_digest = hashlib.sha256(raw_bytes).hexdigest()
    sha512_digest = hashlib.sha512(raw_bytes).hexdigest()

    ipv4s = sorted(set(_IPV4_RE.findall(text)))[:50]
    urls = sorted(set(_URL_RE.findall(text)))[:30]
    emails = sorted(set(_EMAIL_RE.findall(text)))[:30]
    cves = sorted({c.upper() for c in _CVE_RE.findall(text)})[:30]
    sha256_iocs = sorted({h.lower() for h in _SHA256_RE.findall(text)})[:20]
    md5_iocs = sorted({h.lower() for h in _MD5_RE.findall(text)})[:20]
    domains = sorted({d.lower() for d in _DOMAIN_RE.findall(text)})[:40]

    timeline = []
    for line_no, line in enumerate(text.splitlines()[:1000], start=1):
        ts_match = _TS_RE.search(line)
        if ts_match:
            timeline.append({
                "line": line_no,
                "timestamp_raw": ts_match.group(0),
                "excerpt": line.strip()[:220],
            })

    acquired_at = datetime.now(UTC).isoformat()
    return {
        "schema": "yemen-ai.forensic-report",
        "schema_version": "1.0",
        "case_label": case_label.strip() or "IR-TRIAGE",
        "artifact_name": filename.strip() or "artifact.txt",
        "acquired_by": actor_id[:120],
        "acquired_at_utc": acquired_at,
        "byte_length": len(raw_bytes),
        "line_count": len(text.splitlines()),
        "hashes": {
            "sha256": sha256_digest,
            "sha512": sha512_digest,
        },
        "iocs": {
            "ipv4": ipv4s,
            "urls": urls,
            "domains": domains,
            "emails": emails,
            "cves": cves,
            "sha256": sha256_iocs,
            "md5": md5_iocs,
        },
        "ioc_total": len(ipv4s) + len(urls) + len(domains) + len(emails) + len(cves) + len(sha256_iocs) + len(md5_iocs),
        "timeline": timeline[:100],
        "chain_of_custody": [
            {
                "event": "artifact_ingested_readonly",
                "actor": actor_id[:120],
                "timestamp_utc": acquired_at,
                "sha256": sha256_digest,
            }
        ],
        "limitations": [
            "Read-only automated extraction only; extracted IOCs are leads and not proof of maliciousness.",
            "SHA-256/SHA-512 digests verify content integrity after ingestion, not legal admissibility or origin signature.",
            "Original raw evidence should remain preserved offline outside this triage copy.",
        ],
    }
