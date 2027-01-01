"""Zero-cost Sigma & YARA Detection Rule Lab: syntax validation and deterministic sample matching."""

from __future__ import annotations

import re
from typing import Any


def validate_and_test_detection_rule(
    *,
    rule_type: str,
    rule_text: str,
    sample_text: str = "",
) -> dict[str, Any]:
    rtype = (rule_type or "sigma").strip().lower()
    text = (rule_text or "").strip()
    sample = sample_text or ""
    if not text:
        raise ValueError("Detection rule text cannot be empty.")

    issues: list[str] = []
    matched_tokens: list[str] = []

    if rtype == "yara":
        has_header = bool(re.search(r"rule\s+[A-Za-z_][A-Za-z0-9_]*\s*\{", text))
        has_strings = "strings:" in text
        has_condition = "condition:" in text
        if not has_header:
            issues.append("Missing valid YARA `rule <name> {` header.")
        if not has_strings:
            issues.append("Missing `strings:` section.")
        if not has_condition:
            issues.append("Missing `condition:` section.")
        literals = re.findall(r'\$[A-Za-z0-9_]+\s*=\s*"([^"]+)"', text)
        for lit in literals:
            if lit and lit in sample:
                matched_tokens.append(lit)
        valid = len(issues) == 0
        matched = valid and bool(matched_tokens)
    else:
        # Sigma YAML rule validation
        rtype = "sigma"
        for required_key in ("title:", "logsource:", "detection:", "level:"):
            if required_key not in text:
                issues.append(f"Missing required Sigma key `{required_key}`.")
        if "condition:" not in text:
            issues.append("Missing `detection.condition:` field.")
        quoted = re.findall(r"['\"]([^'\"]{2,80})['\"]", text)
        dash_vals = re.findall(r"^\s*-\s+([A-Za-z0-9_./:-]{3,80})\s*$", text, re.MULTILINE)
        candidates = list(dict.fromkeys(quoted + dash_vals))
        sample_low = sample.lower()
        for tok in candidates:
            if tok.lower() in sample_low:
                matched_tokens.append(tok)
        valid = len(issues) == 0
        matched = valid and bool(matched_tokens)

    return {
        "rule_type": rtype,
        "valid": valid,
        "issues": issues,
        "matched": matched,
        "matched_tokens": matched_tokens,
        "sample_evaluated": bool(sample.strip()),
    }
