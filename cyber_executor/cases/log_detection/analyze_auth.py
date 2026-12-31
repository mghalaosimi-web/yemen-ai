"""Offline triage of synthetic SSH authentication events."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

LOG_PATH = Path(__file__).with_name("auth.log")
FAILURE_PATTERNS = (
    re.compile(r"Failed password for (?:invalid user )?(?P<user>\S+) from (?P<ip>\d{1,3}(?:\.\d{1,3}){3})"),
    re.compile(r"authentication failure; user=(?P<user>\S+) rhost=(?P<ip>\d{1,3}(?:\.\d{1,3}){3})"),
)
SUCCESS_PATTERN = re.compile(r"Accepted (?:publickey|password) for (?P<user>\S+) from (?P<ip>\d{1,3}(?:\.\d{1,3}){3})")
FAILURE_THRESHOLD = 3


def analyze_auth_log(text: str) -> dict:
    events: list[dict] = []
    by_ip: dict[str, dict] = defaultdict(lambda: {"failed": 0, "successful": 0, "users": set(), "lines": []})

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
        record = by_ip[ip]
        record["failed" if event_type == "failure" else "successful"] += 1
        record["users"].add(user)
        record["lines"].append(line_number)
        events.append({
            "line": line_number,
            "event": event_type,
            "source_ip": ip,
            "username": user,
            "evidence": line[:240],
        })

    findings = []
    for ip, record in sorted(by_ip.items()):
        failed = record["failed"]
        if failed >= FAILURE_THRESHOLD:
            findings.append({
                "rule_id": "AUTH-BRUTEFORCE-001",
                "severity": "medium",
                "source_ip": ip,
                "failed_attempts": failed,
                "successful_attempts": record["successful"],
                "usernames": sorted(record["users"]),
                "evidence_lines": record["lines"],
                "confidence": "medium",
                "reason": f"{failed} failed authentication events meet the training threshold of {FAILURE_THRESHOLD}.",
                "caution": "A threshold match is a triage signal, not proof of compromise or malicious intent.",
            })

    return {
        "source": "bundled synthetic auth.log",
        "total_parsed_events": len(events),
        "failed_events": sum(1 for event in events if event["event"] == "failure"),
        "successful_events": sum(1 for event in events if event["event"] == "success"),
        "threshold": FAILURE_THRESHOLD,
        "findings": findings,
        "timeline": events,
        "limitations": [
            "Synthetic training data only; no live host or network was queried.",
            "No IP blocking or account action was performed.",
            "The threshold is illustrative and requires environment-specific tuning.",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(analyze_auth_log(LOG_PATH.read_text(encoding="utf-8")), ensure_ascii=False, sort_keys=True))
