"""Audit every maintained dependency profile with pip-audit.

The Pillow advisory exception is deliberately narrow and time-limited. All other
vulnerability findings in every profile remain blocking.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

PILLOW_ADVISORY_IDS = {"GHSA-rr9w-vmjp-9cg9", "CVE-2026-137940"}
PILLOW_VERSION = "13.0.0"
EXCEPTION_EXPIRES = date(2027, 1, 10)

# Audit profiles independently: combining optional stacks can create artificial
# resolver conflicts because these profiles are intentionally installed separately.
AUDIT_PROFILES = (
    ("runtime + E2E", ("requirements.txt", "requirements-e2e.txt")),
    ("automation tools", ("requirements-tools-automation.txt",)),
    ("geospatial tools", ("requirements-tools-geospatial.txt",)),
    ("media tools", ("requirements-tools-media.txt",)),
)


def evaluate_audit(status: int, output: str, today: date) -> tuple[int, str]:
    if status == 0:
        return 0, "Dependency audit passed."
    if status != 1 or not output.strip():
        return status or 1, "pip-audit failed to produce a valid vulnerability report."

    try:
        report = json.loads(output)
    except json.JSONDecodeError:
        return 1, "pip-audit output was not valid JSON."

    findings: list[tuple[str, str, str, tuple[str, ...]]] = []
    for dependency in report.get("dependencies", []):
        for vulnerability in dependency.get("vulns", []):
            findings.append(
                (
                    str(dependency.get("name", "")).lower(),
                    str(dependency.get("version", "")),
                    str(vulnerability.get("id", "")),
                    tuple(vulnerability.get("fix_versions") or []),
                )
            )

    allowed = [
        finding
        for finding in findings
        if finding[0] == "pillow"
        and finding[1] == PILLOW_VERSION
        and finding[2] in PILLOW_ADVISORY_IDS
        and not finding[3]
    ]
    if len(findings) == 1 and len(allowed) == 1 and today < EXCEPTION_EXPIRES:
        return (
            0,
            "TEMPORARY SECURITY EXCEPTION: Pillow 13.0.0 "
            "GHSA-rr9w-vmjp-9cg9 has no patched release; this repository "
            "does not call PIL.ImageMath. Re-review before "
            f"{EXCEPTION_EXPIRES.isoformat()}.",
        )

    details = "; ".join(
        f"{name} {version}: {advisory} (fixes: {', '.join(fixes) or 'none'})"
        for name, version, advisory, fixes in findings
    )
    if today >= EXCEPTION_EXPIRES and allowed:
        details = f"Pillow exception expired on {EXCEPTION_EXPIRES}: {details}"
    return 1, details or "pip-audit failed without listing vulnerabilities."


def find_imagemath_usage(root: Path) -> list[str]:
    """Keep the Pillow exception valid only while runtime code avoids ImageMath."""
    matches = []
    for area in ("app", "backend"):
        source_root = root / area
        if not source_root.exists():
            continue
        for source in source_root.rglob("*.py"):
            try:
                if "ImageMath" in source.read_text(encoding="utf-8"):
                    matches.append(str(source.relative_to(root)))
            except (OSError, UnicodeError):
                matches.append(str(source.relative_to(root)))
    return matches


def audit_profile(
    root: Path,
    label: str,
    requirements: tuple[str, ...],
    today: date,
    output_dir: Path | None = None,
) -> tuple[int, str]:
    command = [
        sys.executable, "-m", "pip_audit",
        *[argument for path in requirements for argument in ("-r", str(root / path))],
        "--format=json", "--desc=off",
    ]
    result = subprocess.run(  # noqa: S603 - fixed executable/arguments, no shell or user input
        command, capture_output=True, text=True, check=False
    )
    status, message = evaluate_audit(result.returncode, result.stdout, today)
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
        report_bytes = result.stdout.encode("utf-8")
        report_path = output_dir / f"{slug}.json"
        report_path.write_bytes(report_bytes or json.dumps({
            "error": "pip-audit produced no JSON output",
            "exit_code": result.returncode,
            "stderr": result.stderr[-4000:],
        }, sort_keys=True).encode("utf-8"))
        metadata = {
            "schema": "yemen-ai.dependency-audit-evidence",
            "profile": label,
            "requirements": list(requirements),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "exit_code": result.returncode,
            "status": "passed" if status == 0 else "failed",
            "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
        }
        (output_dir / f"{slug}.metadata.json").write_text(
            json.dumps(metadata, sort_keys=True, indent=2) + "\\n",
            encoding="utf-8",
        )
    details = f"[{label}] {message}"
    if result.stderr.strip() and status != 0:
        details += f"\n{result.stderr.strip()}"
    return status, details


def main() -> int:
    repository_root = Path(__file__).resolve().parents[1]
    imagemath_references = find_imagemath_usage(repository_root)
    if imagemath_references:
        print(
            "Pillow exception is no longer valid; ImageMath references found: "
            + ", ".join(imagemath_references),
            file=sys.stderr,
        )
        return 1

    today = datetime.now(timezone.utc).date()
    failures = []
    output_dir_value = os.getenv("CYBER_AUDIT_OUTPUT_DIR", "").strip()
    output_dir = Path(output_dir_value) if output_dir_value else None
    for label, requirements in AUDIT_PROFILES:
        status, message = audit_profile(repository_root, label, requirements, today, output_dir)
        print(message)
        if status != 0:
            failures.append(label)

    if failures:
        print("Dependency audit failed for: " + ", ".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
