"""Offline correlation of synthetic SSH authentication events and incident candidates."""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

LOG_PATH = Path(__file__).with_name("auth.log")
FAILURE_PATTERNS = (
    re.compile(r"Failed password for (?:invalid user )?(?P<user>\\S+) from (?P<ip>\\d{1,3}(?:\\.\\d{1,3}){3})"),
    re.compile(r"authentication failure; user=(?P<user>\\S+) rhost=(?P<ip>\\d{1,3}(?:\\.\\d{1,3}){3})"),
)
SUCCESS_PATTERN = re.compile(r"Accepted (?:publickey|password) for (?P<user>\\S+) from (?P<ip>\\d{1,3}(?:\\.\\d{1,3}){3})")
TIMESTAMP_PATTERN = re.compile(r"^(?P<timestamp>(?:[A-Z][a-z]{2}\\s+\\d{1,2}\\s+\\d{2}:\\d{2}:\\d{2})|(?:\\d{4}-\\d{2}-\\d{2}[T ][^ ]+))")
FAILURE_THRESHOLD = 3
DETECTION_RULES = (
    {
        "rule_id": "AUTH-BRUTEFORCE-001",
        "version": "1.0.0",
        "severity": "medium",
        "description": "Three or more failed authentication events from one source address.",
        "mitre_attack": ["T1110.001"],
        "threshold": FAILURE_THRESHOLD,
    },
    {
        "rule_id": "AUTH-FAILURE-THEN-SUCCESS-002",
        "version": "1.0.0",
        "severity": "high",
        "description": "A successful authentication follows repeated failures from the same source address.",
        "mitre_attack": ["T1110.001", "T1078"],
        "threshold": FAILURE_THRESHOLD,
    },
)


def _event_id(line_number: int, line: str) -> str:
    return hashlib.sha256(f"{line_number}:{line}".encode("utf-8")).hexdigest()[:20]


def _incident_id(rule_id: str, ip: str, event_ids: list[str]) -> str:
    material = "|".join([rule_id, ip, *event_ids])
    return "INC-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:16].upper()


def analyze_auth_log(text: str) -> dict:
    events: list[dict] = []
    by_ip: dict[str, dict] = defaultdict(
        lambda: {"failed": [], "successful": [], "users": set()}
    )

    for line_number, line in enumerate(text.splitlines(), start=1):
        match = next((pattern.search(line) for pattern in FAILURE_PATTERNS if pattern.search(line)), None)
        event_type = "failure"
        if match is None:
            match = SUCCESS_PATTERN.search(line)
            event_type = "success"
        if match is None:
            continue

        ip = match.group("ip")
        user = match.group("user")
        timestamp_match = TIMESTAMP_PATTERN.search(line)
        timestamp_raw = timestamp_match.group("timestamp") if timestamp_match else None
        event = {
            "event_id": _event_id(line_number, line),
            "line": line_number,
            "timestamp_raw": timestamp_raw,
            "event": event_type,
            "source_ip": ip,
            "username": user,
            "evidence": line[:240],
        }
        events.append(event)
        record = by_ip[ip]
        record["failed" if event_type == "failure" else "successful"].append(event)
        record["users"].add(user)

    findings = []
    incidents = []
    for ip, record in sorted(by_ip.items()):
        failed = record["failed"]
        successful = record["successful"]
        if len(failed) < FAILURE_THRESHOLD:
            continue

        successful_after_failures = [
            event for event in successful if event["line"] > failed[-1]["line"]
        ]
        related = sorted(failed + successful_after_failures, key=lambda event: event["line"])
        related_ids = [event["event_id"] for event in related]
        rules = [DETECTION_RULES[0]]
        if successful_after_failures:
            rules.append(DETECTION_RULES[1])

        for rule in rules:
            finding = {
                "rule_id": rule["rule_id"],
                "rule_version": rule["version"],
                "severity": rule["severity"],
                "source_ip": ip,
                "failed_attempts": len(failed),
                "successful_attempts": len(successful_after_failures),
                "usernames": sorted(record["users"]),
                "evidence_lines": [event["line"] for event in related],
                "related_event_ids": related_ids,
                "mitre_attack": list(rule["mitre_attack"]),
                "confidence": "high" if successful_after_failures else "medium",
                "reason": rule["description"],
                "caution": "A correlation is an investigation lead, not proof of compromise or malicious intent.",
            }
            findings.append(finding)
            incidents.append({
                "incident_id": _incident_id(rule["rule_id"], ip, related_ids),
                "rule_id": rule["rule_id"],
                "title": "Repeated SSH authentication failures" if not successful_after_failures else "Repeated failures followed by successful authentication",
                "severity": rule["severity"],
                "status": "open_for_review",
                "source_ip": ip,
                "related_event_ids": related_ids,
                "first_seen": related[0]["timestamp_raw"],
                "last_seen": related[-1]["timestamp_raw"],
                "recommended_actions": [
                    "Preserve the original log and record its acquisition context.",
                    "Correlate the source, account, host and time window with independent telemetry.",
                    "Validate whether the successful authentication was expected before containment.",
                ],
                "automation_performed": False,
            })

    return {
        "source": "bundled synthetic auth.log",
        "total_parsed_events": len(events),
        "failed_events": sum(1 for event in events if event["event"] == "failure"),
        "successful_events": sum(1 for event in events if event["event"] == "success"),
        "detection_rules": list(DETECTION_RULES),
        "findings": findings,
        "incident_candidates": incidents,
        "timeline": events,
        "limitations": [
            "Synthetic training data only; no live host or network was queried.",
            "No IP blocking, account lockout, host change or containment action was performed.",
            "Syslog timestamps without a year or timezone are preserved as raw text and are not normalized.",
            "Thresholds are illustrative and require environment-specific tuning.",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(analyze_auth_log(LOG_PATH.read_text(encoding="utf-8")), ensure_ascii=False, sort_keys=True))
