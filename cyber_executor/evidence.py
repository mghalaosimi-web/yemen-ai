"""Canonical, redacted and tamper-evident evidence reports for cyber jobs."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

SCHEMA_VERSION = "1.0"
_SECRET_PATTERNS = (
    re.compile(r"""(?i)(authorization["']?\s*:\s*["']?bearer\s+)[A-Za-z0-9._~+/-]+=*"""),
    re.compile(r"""(?i)(\b(?:access[_-]?token|refresh[_-]?token|api[_-]?key|token|password|secret)\b["']?\s*[:=]\s*["']?)([^"'\s,;}]+)"""),
)


def redact_output(value: str, limit: int = 16_000) -> tuple[str, bool]:
    """Redact common credential forms before output is returned or hashed."""
    redacted = value
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(r"\1[REDACTED]", redacted)
    return redacted[:limit], len(redacted) > limit


def sha256_json(value: Any) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_evidence_report(
    *,
    job_id: str,
    scenario_id: str,
    actor_id: str,
    target_id: str | None,
    status: str,
    started_at: str,
    completed_at: str,
    commands: list[dict],
    execution_note: str,
) -> dict:
    """Build a stable report manifest; raw output remains in the bounded command records."""
    artifacts = []
    for item in commands:
        artifacts.append({
            "tool": item.get("tool", "unknown"),
            "status": item.get("status", "unknown"),
            "exit_code": item.get("exit_code"),
            "duration_ms": item.get("duration_ms", 0),
            "output_sha256": item.get("output_sha256", ""),
            "output_truncated": bool(item.get("output_truncated", False)),
        })
    report = {
        "schema": "yemen-ai.cyber-evidence",
        "schema_version": SCHEMA_VERSION,
        "job_id": job_id,
        "scenario_id": scenario_id,
        "actor_id": actor_id[:160],
        "target_id": target_id,
        "status": status,
        "started_at": started_at,
        "completed_at": completed_at,
        "hash_algorithm": "SHA-256",
        "artifacts": artifacts,
        "execution_note": execution_note,
        "integrity_note": "The digest detects accidental or subsequent content changes; it is not a digital signature or proof of origin.",
    }
    report["evidence_sha256"] = sha256_json(report)
    return report



def verify_evidence_bundle(report: dict, commands: list[dict] | None = None) -> bool:
    """Verify the manifest digest and, when supplied, every bounded output digest."""
    if not isinstance(report, dict):
        return False
    supplied_digest = report.get("evidence_sha256")
    if not isinstance(supplied_digest, str) or len(supplied_digest) != 64:
        return False
    manifest = dict(report)
    manifest.pop("evidence_sha256", None)
    if sha256_json(manifest) != supplied_digest:
        return False

    if commands is None:
        return True
    for item in commands:
        if not isinstance(item, dict):
            return False
        stdout = item.get("stdout", "")
        stderr = item.get("stderr", "")
        if not isinstance(stdout, str) or not isinstance(stderr, str):
            return False
        expected = hashlib.sha256((stdout + "\n" + stderr).encode("utf-8")).hexdigest()
        if item.get("output_sha256") != expected:
            return False

    artifacts = report.get("artifacts")
    if not isinstance(artifacts, list) or len(artifacts) != len(commands):
        return False
    for artifact, command in zip(artifacts, commands):
        if not isinstance(artifact, dict):
            return False
        expected_artifact = {
            "tool": command.get("tool", "unknown"),
            "status": command.get("status", "unknown"),
            "exit_code": command.get("exit_code"),
            "duration_ms": command.get("duration_ms", 0),
            "output_sha256": command.get("output_sha256", ""),
            "output_truncated": bool(command.get("output_truncated", False)),
        }
        if artifact != expected_artifact:
            return False
    return True
