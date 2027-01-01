from datetime import datetime, timedelta, timezone

from app.services.cyber_execution_policy import (
    AuthorizationGrant,
    ExecutionRequest,
    evaluate_execution_policy,
)


NOW = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)


def _grant(target="lab:juice-shop-01", operations=frozenset({"active_lab_scenario", "passive_check"})):
    return AuthorizationGrant(
        target_id=target,
        allowed_operations=operations,
        starts_at=NOW - timedelta(minutes=1),
        expires_at=NOW + timedelta(minutes=10),
        grant_id="grant-123",
    )


def test_static_analysis_is_offline_and_needs_no_target_grant():
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-1",
        operation="static_analysis",
        environment="offline_worker",
    )
    decision = evaluate_execution_policy(request, now=NOW)
    assert decision.allowed is True
    assert decision.grant_id is None


def test_static_analysis_rejects_network_target():
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-1",
        operation="static_analysis",
        environment="offline_worker",
        target_id="https://example.test",
    )
    decision = evaluate_execution_policy(request, now=NOW)
    assert decision.allowed is False
    assert decision.reason_code == "STATIC_ANALYSIS_MUST_BE_OFFLINE"


def test_active_scenario_requires_allowlisted_scenario_and_per_run_approval():
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-2",
        operation="active_lab_scenario",
        environment="isolated_lab",
        target_id="lab:juice-shop-01",
        scenario_id="juice_shop_guided_sqli",
    )
    pending = evaluate_execution_policy(request, now=NOW, grant=_grant())
    assert pending.allowed is False
    assert pending.reason_code == "PER_RUN_APPROVAL_REQUIRED"
    assert pending.requires_human_approval is True

    approved = ExecutionRequest(**{**request.__dict__, "explicit_approval": True})
    allowed = evaluate_execution_policy(approved, now=NOW, grant=_grant())
    assert allowed.allowed is True
    assert allowed.grant_id == "grant-123"


def test_active_scenario_rejects_arbitrary_scenario_and_wrong_target():
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-3",
        operation="active_lab_scenario",
        environment="isolated_lab",
        target_id="lab:juice-shop-01",
        scenario_id="arbitrary-shell",
        explicit_approval=True,
    )
    denied = evaluate_execution_policy(request, now=NOW, grant=_grant())
    assert denied.reason_code == "SCENARIO_NOT_ALLOWLISTED"

    valid_scenario = ExecutionRequest(**{**request.__dict__, "scenario_id": "juice_shop_guided_sqli"})
    mismatch = evaluate_execution_policy(valid_scenario, now=NOW, grant=_grant("lab:other"))
    assert mismatch.reason_code == "TARGET_SCOPE_MISMATCH"


def test_expired_grant_is_denied():
    expired = AuthorizationGrant(
        target_id="asset:owned-1",
        allowed_operations=frozenset({"passive_check"}),
        starts_at=NOW - timedelta(hours=2),
        expires_at=NOW - timedelta(seconds=1),
        grant_id="expired",
    )
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-4",
        operation="passive_check",
        environment="authorized_asset",
        target_id="asset:owned-1",
    )
    decision = evaluate_execution_policy(request, now=NOW, grant=expired)
    assert decision.reason_code == "AUTHORIZATION_EXPIRED"


def test_resource_limits_are_clamped():
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-5",
        operation="static_analysis",
        environment="offline_worker",
        requested_wall_seconds=999999,
        requested_memory_mb=999999,
        requested_cpu_millicores=999999,
        requested_storage_mb=999999,
    )
    decision = evaluate_execution_policy(request, now=NOW)
    assert decision.max_wall_seconds == 900
    assert decision.max_memory_mb == 2048
    assert decision.max_cpu_millicores == 2000
    assert decision.max_storage_mb == 2048


def test_offline_lab_scenario_allows_only_catalogued_scenarios_without_target():
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-offline-1",
        operation="offline_lab_scenario",
        environment="offline_worker",
        scenario_id="python_sast_basics",
    )
    decision = evaluate_execution_policy(request, now=NOW)
    assert decision.allowed is True
    assert decision.grant_id is None

    unknown = ExecutionRequest(**{**request.__dict__, "scenario_id": "arbitrary-shell"})
    denied = evaluate_execution_policy(unknown, now=NOW)
    assert denied.allowed is False
    assert denied.reason_code == "SCENARIO_NOT_ALLOWLISTED"


def test_offline_lab_scenario_rejects_network_targets():
    request = ExecutionRequest(
        actor_id="user-1",
        job_id="job-offline-2",
        operation="offline_lab_scenario",
        environment="offline_worker",
        target_id="https://example.com",
        scenario_id="python_sast_basics",
    )
    decision = evaluate_execution_policy(request, now=NOW)
    assert decision.allowed is False
    assert decision.reason_code == "OFFLINE_SCENARIO_MUST_BE_LOCAL"


def test_new_offline_and_webgoat_scenarios_are_policy_allowlisted():
    for scenario_id in ("python_sast_extended", "soc_auth_timeline"):
        request = ExecutionRequest(
            actor_id="user-1",
            job_id=f"job-{scenario_id}",
            operation="offline_lab_scenario",
            environment="offline_worker",
            scenario_id=scenario_id,
        )
        assert evaluate_execution_policy(request, now=NOW).allowed is True

    webgoat = ExecutionRequest(
        actor_id="user-1",
        job_id="job-webgoat",
        operation="active_lab_scenario",
        environment="isolated_lab",
        target_id="lab:webgoat-01",
        scenario_id="webgoat_lab_readiness",
        explicit_approval=True,
    )
    grant = _grant(target="lab:webgoat-01")
    assert evaluate_execution_policy(webgoat, now=NOW, grant=grant).allowed is True
