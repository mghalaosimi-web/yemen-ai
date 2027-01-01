"""Fail-closed authorization policy for future isolated cyber execution jobs.

This module deliberately does not execute commands. It evaluates a structured,
scenario-based request before an isolated execution gateway may accept a job.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import FrozenSet, Literal

Operation = Literal["static_analysis", "offline_lab_scenario", "passive_check", "active_lab_scenario"]
Environment = Literal["offline_worker", "authorized_asset", "isolated_lab"]

# These are product-owned scenario identifiers, not arbitrary shell commands.
APPROVED_LAB_SCENARIOS: FrozenSet[str] = frozenset({
    "juice_shop_guided_sqli",
    "juice_shop_rest_security_audit",
    "juice_shop_guided_xss",
    "webgoat_lab_readiness",
    "webgoat_lesson_catalog_probe",
    "webgoat_auth_lesson_probe",
})

APPROVED_OFFLINE_SCENARIOS: FrozenSet[str] = frozenset({
    "python_sast_basics",
    "python_sast_extended",
    "soc_auth_timeline",
    "soc_web_attack_triage",
    "linux_permissions_basics",
    "log_detection_bruteforce",
})

MAX_WALL_SECONDS = 900
MAX_MEMORY_MB = 2048
MAX_CPU_MILLICORES = 2000
MAX_STORAGE_MB = 2048


@dataclass(frozen=True)
class AuthorizationGrant:
    """A short-lived grant for one exact target and a bounded operation set."""

    target_id: str
    allowed_operations: FrozenSet[Operation]
    starts_at: datetime
    expires_at: datetime
    grant_id: str


@dataclass(frozen=True)
class ExecutionRequest:
    """Structured intent; intentionally has no arbitrary command or shell field."""

    actor_id: str
    job_id: str
    operation: Operation
    environment: Environment
    target_id: str | None = None
    scenario_id: str | None = None
    explicit_approval: bool = False
    requested_wall_seconds: int = 300
    requested_memory_mb: int = 512
    requested_cpu_millicores: int = 500
    requested_storage_mb: int = 256


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason_code: str
    message: str
    requires_human_approval: bool
    max_wall_seconds: int
    max_memory_mb: int
    max_cpu_millicores: int
    max_storage_mb: int
    grant_id: str | None = None


def _utc(value: datetime) -> datetime | None:
    """Normalize aware datetimes to UTC; reject naive timestamps."""
    if value.tzinfo is None or value.utcoffset() is None:
        return None
    return value.astimezone(timezone.utc)


def _deny(code: str, message: str, *, approval: bool = False) -> PolicyDecision:
    return PolicyDecision(
        allowed=False,
        reason_code=code,
        message=message,
        requires_human_approval=approval,
        max_wall_seconds=0,
        max_memory_mb=0,
        max_cpu_millicores=0,
        max_storage_mb=0,
    )


def evaluate_execution_policy(
    request: ExecutionRequest,
    *,
    now: datetime,
    grant: AuthorizationGrant | None = None,
) -> PolicyDecision:
    """Return a fail-closed decision for a structured cyber task.

    Static analysis is offline-only. Passive checks require an exact, current
    target grant. Active scenarios are restricted to the isolated lab and to
    product-owned scenario IDs, and require per-run explicit approval.
    """
    current = _utc(now)
    if current is None:
        return _deny("INVALID_CLOCK", "A timezone-aware evaluation time is required.")

    if not request.actor_id.strip() or not request.job_id.strip():
        return _deny("INVALID_IDENTITY", "Actor and job identifiers are required.")

    if request.operation == "static_analysis":
        if request.environment != "offline_worker" or request.target_id is not None:
            return _deny(
                "STATIC_ANALYSIS_MUST_BE_OFFLINE",
                "Static analysis must run offline without a network target.",
            )
        return _allow(request, grant_id=None, approval=False)

    if request.operation == "offline_lab_scenario":
        if request.environment != "offline_worker" or request.target_id is not None:
            return _deny(
                "OFFLINE_SCENARIO_MUST_BE_LOCAL",
                "Offline scenarios must run in an offline worker without a network target.",
            )
        if request.scenario_id not in APPROVED_OFFLINE_SCENARIOS:
            return _deny(
                "SCENARIO_NOT_ALLOWLISTED",
                "The requested offline scenario is not in the approved catalog.",
            )
        return _allow(request, grant_id=None, approval=True)

    if request.operation == "passive_check":
        if request.environment != "authorized_asset" or not request.target_id:
            return _deny(
                "PASSIVE_CHECK_SCOPE_REQUIRED",
                "A passive check requires one explicitly selected authorized asset.",
            )
        decision = _validate_grant(request, grant, current)
        if decision is not None:
            return decision
        return _allow(request, grant_id=grant.grant_id, approval=False)

    if request.operation == "active_lab_scenario":
        if request.environment != "isolated_lab":
            return _deny(
                "ACTIVE_TEST_REQUIRES_ISOLATED_LAB",
                "Active scenarios are allowed only in an isolated training lab.",
            )
        if not request.target_id or not request.scenario_id:
            return _deny(
                "LAB_SCOPE_REQUIRED",
                "A lab target and a named scenario are required.",
            )
        if request.scenario_id not in APPROVED_LAB_SCENARIOS:
            return _deny(
                "SCENARIO_NOT_ALLOWLISTED",
                "The requested scenario is not in the approved lab catalog.",
            )
        decision = _validate_grant(request, grant, current)
        if decision is not None:
            return decision
        if not request.explicit_approval:
            return _deny(
                "PER_RUN_APPROVAL_REQUIRED",
                "Explicit approval is required for each active lab run.",
                approval=True,
            )
        return _allow(request, grant_id=grant.grant_id, approval=True)

    return _deny("UNKNOWN_OPERATION", "Unknown execution operation.")


def _validate_grant(
    request: ExecutionRequest,
    grant: AuthorizationGrant | None,
    now: datetime,
) -> PolicyDecision | None:
    if grant is None:
        return _deny("AUTHORIZATION_GRANT_REQUIRED", "A recorded authorization grant is required.")
    starts = _utc(grant.starts_at)
    expires = _utc(grant.expires_at)
    if starts is None or expires is None or expires <= starts:
        return _deny("INVALID_AUTHORIZATION_WINDOW", "The authorization time window is invalid.")
    if now < starts or now >= expires:
        return _deny("AUTHORIZATION_EXPIRED", "The authorization grant is not currently valid.")
    if not grant.grant_id.strip() or grant.target_id != request.target_id:
        return _deny("TARGET_SCOPE_MISMATCH", "The grant does not authorize this exact target.")
    if request.operation not in grant.allowed_operations:
        return _deny("OPERATION_NOT_GRANTED", "The grant does not include this operation.")
    return None


def _allow(
    request: ExecutionRequest,
    *,
    grant_id: str | None,
    approval: bool,
) -> PolicyDecision:
    return PolicyDecision(
        allowed=True,
        reason_code="ALLOWED",
        message="The structured request passed policy checks; execution infrastructure must still enforce isolation.",
        requires_human_approval=approval,
        max_wall_seconds=_bounded(request.requested_wall_seconds, 30, MAX_WALL_SECONDS),
        max_memory_mb=_bounded(request.requested_memory_mb, 128, MAX_MEMORY_MB),
        max_cpu_millicores=_bounded(request.requested_cpu_millicores, 100, MAX_CPU_MILLICORES),
        max_storage_mb=_bounded(request.requested_storage_mb, 64, MAX_STORAGE_MB),
        grant_id=grant_id,
    )


def _bounded(value: int, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return minimum
    return min(max(value, minimum), maximum)
