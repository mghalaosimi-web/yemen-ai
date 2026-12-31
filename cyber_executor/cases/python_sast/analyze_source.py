"""AST-only Python security checks for bundled source fixtures; never imports or executes them."""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RULES = {
    "PYSEC001": ("high", "Dynamic code execution via eval/exec", "Avoid evaluating untrusted strings; use a constrained parser."),
    "PYSEC002": ("high", "Subprocess invoked with shell=True", "Pass a fixed argument list with shell=False."),
    "PYSEC003": ("high", "Unsafe pickle deserialization", "Do not deserialize untrusted pickle data; use a safe data format."),
    "PYSEC004": ("medium", "yaml.load without an explicit safe loader", "Use yaml.safe_load or an explicit SafeLoader."),
    "PYSEC005": ("medium", "Weak MD5/SHA1 digest", "Use SHA-256 or a modern password-hashing algorithm as appropriate."),
    "PYSEC006": ("high", "TLS certificate verification disabled", "Keep certificate verification enabled and configure a trusted CA."),
    "PYSEC007": ("high", "Possible hardcoded credential", "Load secrets from a secret manager or environment at runtime."),
}


def _name(node: ast.AST) -> str:
    parts = []
    while isinstance(node, (ast.Attribute, ast.Name)):
        if isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        else:
            parts.append(node.id)
            break
    return ".".join(reversed(parts))


def analyze_source(source: str, filename: str = "training.py") -> dict:
    tree = ast.parse(source, filename=filename)
    findings = []
    for node in ast.walk(tree):
        rule_id = None
        if isinstance(node, ast.Call):
            called = _name(node.func)
            if called in {"eval", "exec"}:
                rule_id = "PYSEC001"
            elif called.startswith("subprocess.") and any(
                keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True
                for keyword in node.keywords
            ):
                rule_id = "PYSEC002"
            elif called in {"pickle.load", "pickle.loads"}:
                rule_id = "PYSEC003"
            elif called == "yaml.load" and not any(keyword.arg == "Loader" for keyword in node.keywords):
                rule_id = "PYSEC004"
            elif called in {"hashlib.md5", "hashlib.sha1"}:
                rule_id = "PYSEC005"
            elif called.startswith(("requests.", "httpx.")) and any(
                keyword.arg == "verify" and isinstance(keyword.value, ast.Constant) and keyword.value.value is False
                for keyword in node.keywords
            ):
                rule_id = "PYSEC006"
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            if isinstance(value, ast.Constant) and isinstance(value.value, str) and value.value:
                if any(isinstance(target, ast.Name) and any(token in target.id.lower() for token in ("password", "secret", "api_key", "token")) for target in targets):
                    rule_id = "PYSEC007"
        if rule_id:
            severity, title, remediation = RULES[rule_id]
            findings.append({
                "rule_id": rule_id,
                "severity": severity,
                "title": title,
                "remediation": remediation,
                "file": filename,
                "line": getattr(node, "lineno", 1),
                "confidence": "medium",
            })
    findings.sort(key=lambda item: (item["file"], item["line"], item["rule_id"]))
    return {
        "scanner": "Yemen AI Python AST Security Rules",
        "scanner_version": "1.0.0",
        "files_scanned": 1,
        "findings_count": len(findings),
        "findings": findings,
        "execution": "source parsed as AST; no fixture code imported or executed",
    }


def main() -> None:
    reports = []
    for path in sorted(ROOT.glob("*.py")):
        if path.name in {"analyze_source.py", "__init__.py"}:
            continue
        reports.append(analyze_source(path.read_text(encoding="utf-8"), path.name))
    findings = [finding for report in reports for finding in report["findings"]]
    print(json.dumps({
        "scanner": "Yemen AI Python AST Security Rules",
        "scanner_version": "1.0.0",
        "files_scanned": len(reports),
        "findings_count": len(findings),
        "findings": findings,
        "execution": "source parsed as AST; no fixture code imported or executed",
    }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
