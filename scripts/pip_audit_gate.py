"""Run pip-audit with one narrowly scoped, time-limited Pillow advisory exception.

GHSA-rr9w-vmjp-9cg9 currently has no patched Pillow release. Yemen AI does not
import or call PIL.ImageMath, which is the only vulnerable operation described
by the advisory. All other dependency findings remain blocking.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

PILLOW_ADVISORY_IDS = {"GHSA-rr9w-vmjp-9cg9", "CVE-2026-137940"}
PILLOW_VERSION = "13.0.0"
EXCEPTION_EXPIRES = date(2027, 1, 10)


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
    if (
        len(findings) == 1
        and len(allowed) == 1
        and today < EXCEPTION_EXPIRES
    ):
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

    command = [
        sys.executable,
        "-m",
        "pip_audit",
        "-r",
        "requirements.txt",
        "-r",
        "requirements-e2e.txt",
        "--format=json",
        "--desc=off",
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603 - fixed argv, no shell, no user-controlled command input
    status, message = evaluate_audit(
        result.returncode,
        result.stdout,
        datetime.now(timezone.utc).date(),
    )
    print(message)
    if result.stderr.strip() and status != 0:
        print(result.stderr.strip(), file=sys.stderr)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
