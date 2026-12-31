"""Offline Sigma-style web access log triage over bundled synthetic RFC 5737 logs."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ACCESS_LOG_PATH = Path(__file__).with_name("access.log")

LOG_LINE_RE = re.compile(
    r'^(?P<ip>\d{1,3}(?:\.\d{1,3}){3})\s+\S+\s+\S+\s+\[(?P<timestamp>[^\]]+)\]\s+'
    r'"(?P<method>[A-Z]+)\s+(?P<path>\S+)\s+[^"]+"\s+(?P<status>\d{3})\s+\d+\s+"[^"]*"\s+"(?P<ua>[^"]*)"'
)

WEB_RULES = (
    {
        "rule_id": "WEB-RECON-001",
        "severity": "medium",
        "mitre_attack": ["T1595"],
        "pattern": re.compile(r"(?:/\.env|/\.git/config|/wp-login\.php|nikto|gobuster|dirb)", re.I),
        "title": "Hidden configuration or automated scanner probe",
    },
    {
        "rule_id": "WEB-SQLI-002",
        "severity": "critical",
        "mitre_attack": ["T1190"],
        "pattern": re.compile(r"(?:union(?:\s|%20)+select|or(?:\s|%20)+1=1|sqlmap|information_schema)", re.I),
        "title": "Potential SQL injection probe in URI or User-Agent",
    },
    {
        "rule_id": "WEB-LFI-003",
        "severity": "high",
        "mitre_attack": ["T1083"],
        "pattern": re.compile(r"(?:\.\./|\.\.\\|/etc/passwd|win\.ini)", re.I),
        "title": "Potential path traversal / local file inclusion probe",
    },
)


def analyze_web_access_log(text: str) -> dict:
    events = []
    findings = []
    by_ip = defaultdict(list)
    rule_counts: Counter[str] = Counter()

    for line_no, line in enumerate(text.splitlines(), start=1):
        match = LOG_LINE_RE.match(line.strip())
        if not match:
            continue
        ip = match.group("ip")
        ts = match.group("timestamp")
        path = match.group("path")
        status = int(match.group("status"))
        ua = match.group("ua")
        event_id = hashlib.sha256(f"{line_no}:{line}".encode()).hexdigest()[:20]
        event = {
            "event_id": event_id,
            "line": line_no,
            "timestamp_raw": ts,
            "source_ip": ip,
            "method": match.group("method"),
            "path": path,
            "status": status,
            "user_agent": ua,
        }
        events.append(event)

        haystack = f"{path} {ua}"
        for rule in WEB_RULES:
            if rule["pattern"].search(haystack):
                rule_counts[rule["rule_id"]] += 1
                by_ip[ip].append(event_id)
                findings.append({
                    "rule_id": rule["rule_id"],
                    "title": rule["title"],
                    "severity": rule["severity"],
                    "mitre_attack": list(rule["mitre_attack"]),
                    "source_ip": ip,
                    "line": line_no,
                    "http_status": status,
                    "event_id": event_id,
                })

    incidents = []
    for ip, ev_ids in sorted(by_ip.items()):
        inc_id = "INC-" + hashlib.sha256(f"WEB|{ip}|{'|'.join(ev_ids)}".encode()).hexdigest()[:16].upper()
        incidents.append({
            "incident_id": inc_id,
            "source_ip": ip,
            "related_event_ids": ev_ids,
            "status": "open_for_review",
            "automation_performed": False,
        })

    return {
        "source": "bundled synthetic access.log",
        "total_parsed_events": len(events),
        "rule_hits": dict(rule_counts),
        "findings": findings,
        "incident_candidates": incidents,
        "timeline": events,
        "limitations": [
            "Synthetic RFC 5737 training logs only; no live server or WAF was modified.",
            "Pattern matches require analyst verification against application logs.",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(analyze_web_access_log(ACCESS_LOG_PATH.read_text(encoding="utf-8")), ensure_ascii=False, sort_keys=True))
