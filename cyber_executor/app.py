"""Allowlisted offline and isolated-lab executor; never accepts shell strings or user code."""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import shutil
import subprocess  # noqa: S404 - fixed executable/argument allowlist only
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from cyber_executor.evidence import build_evidence_report, redact_output

logger = logging.getLogger("cyber_executor")
CASE_ROOT = Path(__file__).resolve().parent / "cases"
MAX_OUTPUT_CHARS = 16_000
COMMAND_TIMEOUT_SECONDS = 45

# Executables and argument vectors are product-owned constants. No shell=True,
# user-controlled paths, command strings, or arbitrary executable names.
SCENARIO_COMMANDS: dict[str, tuple[tuple[str, tuple[str, ...], str], ...]] = {
    "python_sast_basics": (
        ("Bandit", ("bandit", "-r", ".", "-f", "json", "--exit-zero"), "python_sast"),
        ("Ruff", ("ruff", "check", ".", "--output-format", "json"), "python_sast"),
    ),
    "python_sast_extended": (
        ("Bandit", ("bandit", "-r", ".", "-f", "json", "--exit-zero"), "python_sast"),
        ("Ruff", ("ruff", "check", ".", "--output-format", "json"), "python_sast"),
        ("Python AST security rules", ("python", str(CASE_ROOT / "python_sast" / "analyze_source.py")), "python_sast"),
    ),
    "linux_permissions_basics": (
        ("stat", ("stat", "-c", "%A %a %U:%G %n", "./training-file.txt"), "linux_permissions"),
        ("find", ("find", ".", "-maxdepth", "1", "-type", "f", "-printf", "%M %u:%g %p\\n"), "linux_permissions"),
    ),
    "log_detection_bruteforce": (
        ("grep", ("grep", "-Ein", "Failed password|authentication failure|invalid user", "./auth.log"), "log_detection"),
        ("Python SOC triage", ("python", str(CASE_ROOT / "log_detection" / "analyze_auth.py")), "log_detection"),
    ),
    "soc_auth_timeline": (
        ("Python SOC triage", ("python", str(CASE_ROOT / "log_detection" / "analyze_auth.py")), "log_detection"),
    ),
    "soc_web_attack_triage": (
        ("Web access log triage", ("python", str(CASE_ROOT / "log_detection" / "analyze_web.py")), "log_detection"),
    ),
}

app = FastAPI(title="Yemen AI Isolated Cyber Executor", docs_url=None, redoc_url=None, openapi_url=None)


class JobRequest(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    actor_id: str = Field(min_length=1, max_length=160)


def _authorize(authorization: Annotated[str | None, Header()] = None) -> None:
    expected = os.getenv("CYBER_EXECUTOR_TOKEN", "")
    supplied = authorization or ""
    if not expected or not supplied.startswith("Bearer "):
        raise HTTPException(status_code=503, detail="Executor authentication is not configured.")
    if not hmac.compare_digest(supplied[7:], expected):
        raise HTTPException(status_code=401, detail="Invalid executor credential.")


def execute_scenario(scenario_id: str, actor_id: str) -> dict:
    command_specs = SCENARIO_COMMANDS.get(scenario_id)
    if command_specs is None:
        raise ValueError("Scenario is not in the worker allowlist.")

    job_id = uuid.uuid4().hex
    started_at = datetime.now(UTC).isoformat()
    results = []
    overall = "completed"

    for tool_name, argv, case_dir in command_specs:
        executable = shutil.which(argv[0])
        if not executable:
            overall = "worker_misconfigured"
            missing_error = f"{argv[0]} is not installed."
            results.append({
                "tool": tool_name, "argv": list(argv), "exit_code": None,
                "status": "missing_executable", "stdout": "", "stderr": missing_error,
                "duration_ms": 0,
                "output_sha256": hashlib.sha256(("\n" + missing_error).encode("utf-8")).hexdigest(),
                "output_truncated": False,
            })
            break

        cwd = (CASE_ROOT / case_dir).resolve()
        if CASE_ROOT not in cwd.parents or not cwd.is_dir():
            overall = "worker_misconfigured"
            break

        started = time.monotonic()
        try:
            completed = subprocess.run(  # noqa: S603 - fixed allowlisted argv, shell=False, fixed read-only cwd
                [executable, *argv[1:]],
                cwd=str(cwd),
                env={"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/nonexistent", "RUFF_NO_CACHE": "true", "LANG": "C.UTF-8"},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=COMMAND_TIMEOUT_SECONDS,
                check=False,
                shell=False,
                close_fds=True,
            )
            stdout, stdout_truncated = redact_output(completed.stdout, MAX_OUTPUT_CHARS)
            stderr, stderr_truncated = redact_output(completed.stderr, MAX_OUTPUT_CHARS)
            exit_code = completed.returncode
            status = "completed"
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or "")
            stderr = (exc.stderr or "")
            if isinstance(stdout, bytes):
                stdout = stdout.decode("utf-8", "replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", "replace")
            stdout, stdout_truncated = redact_output(stdout, MAX_OUTPUT_CHARS)
            stderr, stderr_truncated = redact_output(stderr, MAX_OUTPUT_CHARS)
            exit_code, status, overall = None, "timed_out", "timed_out"
        except OSError as exc:
            stdout, stdout_truncated = "", False
            stderr, stderr_truncated = redact_output(f"Execution failed: {type(exc).__name__}", MAX_OUTPUT_CHARS)
            exit_code, status, overall = None, "failed", "failed"

        duration_ms = round((time.monotonic() - started) * 1000, 2)
        digest = hashlib.sha256((stdout + "\n" + stderr).encode("utf-8")).hexdigest()
        results.append({
            "tool": tool_name,
            "argv": list(argv),
            "exit_code": exit_code,
            "status": status,
            "stdout": stdout,
            "stderr": stderr,
            "duration_ms": duration_ms,
            "output_sha256": digest,
            "output_truncated": stdout_truncated or stderr_truncated,
        })
        if status != "completed":
            break

    completed_at = datetime.now(UTC).isoformat()
    execution_note = "Real process output from the isolated worker; non-zero tool exit codes are preserved."
    evidence_report = build_evidence_report(
        job_id=job_id,
        scenario_id=scenario_id,
        actor_id=actor_id,
        target_id=None,
        status=overall,
        started_at=started_at,
        completed_at=completed_at,
        commands=results,
        execution_note=execution_note,
    )
    result = {
        "job_id": job_id,
        "scenario_id": scenario_id,
        "status": overall,
        "execution_ok": overall == "completed",
        "started_at": started_at,
        "completed_at": completed_at,
        "commands": results,
        "evidence_sha256": evidence_report["evidence_sha256"],
        "evidence_report": evidence_report,
        "execution_note": execution_note,
    }
    logger.info(
        "cyber_job actor=%s job=%s scenario=%s status=%s evidence_sha256=%s",
        actor_id[:160], job_id, scenario_id, overall, result["evidence_sha256"],
    )
    return result


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "worker": "isolated-scenario-executor"}


@app.post("/v1/jobs", dependencies=[Depends(_authorize)])
def create_job(payload: JobRequest) -> dict:
    if payload.scenario_id not in SCENARIO_COMMANDS:
        raise HTTPException(status_code=404, detail="Unknown offline scenario.")
    return execute_scenario(payload.scenario_id, payload.actor_id)


LAB_SCENARIO_PROFILES = {
    "juice_shop_guided_sqli": {
        "script": CASE_ROOT / "juice_shop" / "sqli_login.py",
        "target_id": "lab:juice-shop-01",
        "tool": "fixed Juice Shop training probe",
        "timeout": 120,
        "note": "Fixed SQLi training request to the private Juice Shop container; credentials and tokens are redacted.",
    },
    "juice_shop_rest_security_audit": {
        "script": CASE_ROOT / "juice_shop" / "rest_audit.py",
        "target_id": "lab:juice-shop-01",
        "tool": "fixed Juice Shop REST & header audit",
        "timeout": 90,
        "note": "Read-only security header and challenge count check against the private Juice Shop container.",
    },
    "juice_shop_guided_xss": {
        "script": CASE_ROOT / "juice_shop" / "xss_probe.py",
        "target_id": "lab:juice-shop-01",
        "tool": "fixed Juice Shop XSS reflection probe",
        "timeout": 90,
        "note": "Fixed-marker search reflection check against the private Juice Shop container; no arbitrary payload.",
    },
    "webgoat_lab_readiness": {
        "script": CASE_ROOT / "webgoat" / "readiness.py",
        "target_id": "lab:webgoat-01",
        "tool": "fixed WebGoat readiness probe",
        "timeout": 130,
        "note": "Readiness-only request to the private WebGoat container; no login or lesson payload was sent.",
    },
    "webgoat_lesson_catalog_probe": {
        "script": CASE_ROOT / "webgoat" / "lesson_catalog.py",
        "target_id": "lab:webgoat-01",
        "tool": "fixed WebGoat lesson endpoint probe",
        "timeout": 110,
        "note": "Read-only WebGoat login and lesson endpoint availability probe.",
    },
    "webgoat_auth_lesson_probe": {
        "script": CASE_ROOT / "webgoat" / "auth_lesson_probe.py",
        "target_id": "lab:webgoat-01",
        "tool": "fixed WebGoat actuator & lesson menu probe",
        "timeout": 110,
        "note": "Read-only WebGoat actuator health and lesson menu endpoint check.",
    },
}
LAB_SCENARIO_IDS = frozenset(LAB_SCENARIO_PROFILES)


def execute_lab_scenario(scenario_id: str, actor_id: str) -> dict:
    """Run a fixed product-owned probe against one private lab service."""
    profile = LAB_SCENARIO_PROFILES.get(scenario_id)
    if profile is None:
        raise ValueError("Lab scenario is not in the worker allowlist.")

    script = Path(profile["script"]).resolve()
    if CASE_ROOT not in script.parents or not script.is_file():
        raise RuntimeError("The approved lab scenario script is missing.")

    started_at = datetime.now(UTC).isoformat()
    started = time.monotonic()
    try:
        completed = subprocess.run(  # noqa: S603 - fixed script path, fixed argv, shell=False
            [sys.executable, str(script)],
            cwd=str(script.parent),
            env={"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=profile["timeout"],
            check=False,
            shell=False,
            close_fds=True,
        )
        stdout, stdout_truncated = redact_output(completed.stdout, MAX_OUTPUT_CHARS)
        stderr, stderr_truncated = redact_output(completed.stderr, MAX_OUTPUT_CHARS)
        exit_code = completed.returncode
        status = "completed"
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        stdout, stdout_truncated = redact_output(stdout, MAX_OUTPUT_CHARS)
        stderr, stderr_truncated = redact_output(stderr, MAX_OUTPUT_CHARS)
        exit_code, status = None, "timed_out"
    except OSError as exc:
        stdout, stdout_truncated = "", False
        stderr, stderr_truncated = redact_output(f"Execution failed: {type(exc).__name__}", MAX_OUTPUT_CHARS)
        exit_code, status = None, "failed"

    duration_ms = round((time.monotonic() - started) * 1000, 2)
    digest = hashlib.sha256((stdout + "\n" + stderr).encode("utf-8")).hexdigest()
    result = {
        "job_id": uuid.uuid4().hex,
        "scenario_id": scenario_id,
        "target_id": profile["target_id"],
        "status": status,
        "execution_ok": status == "completed" and exit_code == 0,
        "started_at": started_at,
        "completed_at": datetime.now(UTC).isoformat(),
        "commands": [{
            "tool": profile["tool"],
            "argv": ["python", script.name],
            "exit_code": exit_code,
            "status": status,
            "stdout": stdout,
            "stderr": stderr,
            "duration_ms": duration_ms,
            "output_sha256": digest,
            "output_truncated": stdout_truncated or stderr_truncated,
        }],
    }
    evidence_report = build_evidence_report(
        job_id=result["job_id"],
        scenario_id=scenario_id,
        actor_id=actor_id,
        target_id=result["target_id"],
        status=status,
        started_at=started_at,
        completed_at=result["completed_at"],
        commands=result["commands"],
        execution_note=profile["note"],
    )
    result["evidence_sha256"] = evidence_report["evidence_sha256"]
    result["evidence_report"] = evidence_report
    result["execution_note"] = profile["note"]
    logger.info(
        "cyber_lab_job actor=%s job=%s scenario=%s status=%s evidence_sha256=%s",
        actor_id[:160], result["job_id"], scenario_id, status, result["evidence_sha256"],
    )
    return result


class LabJobRequest(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    actor_id: str = Field(min_length=1, max_length=160)


@app.post("/v1/labs/jobs", dependencies=[Depends(_authorize)])
def create_lab_job(payload: LabJobRequest) -> dict:
    if payload.scenario_id not in LAB_SCENARIO_IDS:
        raise HTTPException(status_code=404, detail="Unknown isolated lab scenario.")
    return execute_lab_scenario(payload.scenario_id, payload.actor_id)
