from fastapi.testclient import TestClient

from cyber_executor.app import app, execute_scenario


client = TestClient(app)


def test_worker_rejects_missing_and_invalid_credentials(monkeypatch):
    monkeypatch.delenv("CYBER_EXECUTOR_TOKEN", raising=False)
    missing = client.post(
        "/v1/jobs",
        json={"scenario_id": "python_sast_basics", "actor_id": "test-user"},
    )
    assert missing.status_code == 503

    monkeypatch.setenv("CYBER_EXECUTOR_TOKEN", "expected-secret")
    invalid = client.post(
        "/v1/jobs",
        headers={"Authorization": "Bearer wrong-secret"},
        json={"scenario_id": "python_sast_basics", "actor_id": "test-user"},
    )
    assert invalid.status_code == 401


def test_worker_rejects_unknown_scenario_after_authentication(monkeypatch):
    monkeypatch.setenv("CYBER_EXECUTOR_TOKEN", "expected-secret")
    response = client.post(
        "/v1/jobs",
        headers={"Authorization": "Bearer expected-secret"},
        json={"scenario_id": "arbitrary_shell", "actor_id": "test-user"},
    )
    assert response.status_code == 404


def test_lab_worker_requires_auth_and_rejects_unknown_scenario(monkeypatch):
    monkeypatch.delenv("CYBER_EXECUTOR_TOKEN", raising=False)
    missing = client.post(
        "/v1/labs/jobs",
        json={"scenario_id": "juice_shop_guided_sqli", "actor_id": "test-user"},
    )
    assert missing.status_code == 503

    monkeypatch.setenv("CYBER_EXECUTOR_TOKEN", "expected-secret")
    unknown = client.post(
        "/v1/labs/jobs",
        headers={"Authorization": "Bearer expected-secret"},
        json={"scenario_id": "arbitrary_target_scan", "actor_id": "test-user"},
    )
    assert unknown.status_code == 404


def test_lab_worker_uses_fixed_script_and_never_accepts_a_caller_target(monkeypatch):
    import json
    import subprocess

    monkeypatch.setenv("CYBER_EXECUTOR_TOKEN", "expected-secret")
    observed = {}

    def fake_run(argv, **kwargs):
        observed["argv"] = argv
        observed["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            args=argv,
            returncode=0,
            stdout=json.dumps({
                "target": "lab:juice-shop-01",
                "http_status": 200,
                "authentication_success": True,
                "token": "[REDACTED]",
            }),
            stderr="",
        )

    monkeypatch.setattr("cyber_executor.app.subprocess.run", fake_run)
    response = client.post(
        "/v1/labs/jobs",
        headers={"Authorization": "Bearer expected-secret"},
        json={
            "scenario_id": "juice_shop_guided_sqli",
            "actor_id": "test-user",
            "target_url": "https://attacker-controlled.invalid",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["target_id"] == "lab:juice-shop-01"
    assert observed["argv"][1].endswith("/juice_shop/sqli_login.py")
    assert observed["kwargs"]["shell"] is False
    assert observed["kwargs"]["timeout"] == 120
    assert "target_url" not in observed["kwargs"]["env"]
    assert "attacker-controlled.invalid" not in payload["commands"][0]["stdout"]


def test_offline_worker_sets_ruff_no_cache_to_a_boolean(monkeypatch):
    import subprocess

    observed_env = []

    monkeypatch.setattr(
        "cyber_executor.app.shutil.which",
        lambda executable: f"/usr/bin/{executable}",
    )

    def fake_run(argv, **kwargs):
        observed_env.append(kwargs["env"])
        return subprocess.CompletedProcess(
            args=argv,
            returncode=0,
            stdout="{}",
            stderr="",
        )

    monkeypatch.setattr("cyber_executor.app.subprocess.run", fake_run)
    result = execute_scenario("python_sast_basics", "test-user")

    assert result["status"] == "completed"
    assert len(observed_env) == 2
    assert all(env["RUFF_NO_CACHE"] == "true" for env in observed_env)
    assert all(env["HOME"] == "/nonexistent" for env in observed_env)



def test_juice_shop_readiness_accepts_redirects_without_following_them():
    import urllib.error

    from cyber_executor.cases.juice_shop.sqli_login import _response_indicates_ready

    class RedirectingOpener:
        def open(self, url, timeout):
            raise urllib.error.HTTPError(url, 302, "Found", {}, None)

    class UnavailableOpener:
        def open(self, url, timeout):
            raise urllib.error.HTTPError(url, 503, "Unavailable", {}, None)

    assert _response_indicates_ready(RedirectingOpener()) is True
    assert _response_indicates_ready(UnavailableOpener()) is False


def test_juice_shop_probe_requires_expected_training_identity():
    from cyber_executor.cases.juice_shop.sqli_login import _is_expected_training_success

    assert _is_expected_training_success(200, {
        "authentication": {"token": "secret", "umail": "admin@juice-sh.op"}
    }) is True
    assert _is_expected_training_success(200, {
        "authentication": {"token": "secret", "umail": "other@juice-sh.op"}
    }) is False
    assert _is_expected_training_success(302, {
        "authentication": {"token": "secret", "umail": "admin@juice-sh.op"}
    }) is False


def test_soc_auth_triage_builds_evidence_timeline_without_claiming_compromise():
    from cyber_executor.cases.log_detection.analyze_auth import analyze_auth_log

    result = analyze_auth_log(
        "Jan 02 10:00:01 host sshd[1]: Failed password for invalid user guest from 203.0.113.45 port 22 ssh2\n"
        "Jan 02 10:00:02 host sshd[2]: Failed password for root from 203.0.113.45 port 23 ssh2\n"
        "Jan 02 10:00:03 host sshd[3]: authentication failure; user=admin rhost=203.0.113.45\n"
        "Jan 02 10:00:04 host sshd[4]: Accepted publickey for student from 198.51.100.20 port 24 ssh2\n"
    )

    assert result["total_parsed_events"] == 4
    assert result["failed_events"] == 3
    assert result["successful_events"] == 1
    assert result["findings"][0]["rule_id"] == "AUTH-BRUTEFORCE-001"
    assert result["findings"][0]["source_ip"] == "203.0.113.45"
    assert result["findings"][0]["evidence_lines"] == [1, 2, 3]
    assert "not proof of compromise" in result["findings"][0]["caution"]
    assert "No IP blocking" in result["limitations"][1]


def test_soc_timeline_is_registered_as_a_separate_worker_case(monkeypatch):
    import json
    import subprocess

    monkeypatch.setattr("cyber_executor.app.shutil.which", lambda executable: f"/usr/bin/{executable}")

    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(
            args=argv,
            returncode=0,
            stdout=json.dumps({"total_parsed_events": 0, "findings": [], "timeline": []}),
            stderr="",
        )

    monkeypatch.setattr("cyber_executor.app.subprocess.run", fake_run)
    result = execute_scenario("soc_auth_timeline", "test-user")
    assert result["status"] == "completed"
    assert result["scenario_id"] == "soc_auth_timeline"
    assert result["evidence_report"]["schema"] == "yemen-ai.cyber-evidence"


def test_evidence_report_redacts_secrets_and_hashes_canonical_manifest():
    from cyber_executor.evidence import build_evidence_report, redact_output, sha256_json

    output, truncated = redact_output("Authorization: Bearer abc.def.ghi\npassword=super-secret")
    assert "[REDACTED]" in output
    assert "super-secret" not in output
    json_output, _ = redact_output('{"access_token":"json-secret","password":"json-password"}')
    assert "json-secret" not in json_output
    assert "json-password" not in json_output
    assert truncated is False

    report = build_evidence_report(
        job_id="job-1",
        scenario_id="soc_auth_timeline",
        actor_id="user-1",
        target_id=None,
        status="completed",
        started_at="2027-01-01T00:00:00+00:00",
        completed_at="2027-01-01T00:00:01+00:00",
        commands=[{
            "tool": "Python SOC triage",
            "status": "completed",
            "exit_code": 0,
            "duration_ms": 12,
            "output_sha256": "a" * 64,
            "output_truncated": False,
        }],
        execution_note="Offline synthetic evidence.",
    )
    digest = report.pop("evidence_sha256")
    assert digest == sha256_json(report)
    assert report["hash_algorithm"] == "SHA-256"
    assert report["artifacts"][0]["output_sha256"] == "a" * 64
    assert "not a digital signature" in report["integrity_note"]

    from cyber_executor.evidence import verify_evidence_bundle

    command = {
        "stdout": "safe output",
        "stderr": "",
        "output_sha256": __import__("hashlib").sha256(b"safe output\n").hexdigest(),
    }
    verified_report = build_evidence_report(
        job_id="job-verify",
        scenario_id="soc_auth_timeline",
        actor_id="user-1",
        target_id=None,
        status="completed",
        started_at="2027-01-01T00:00:00+00:00",
        completed_at="2027-01-01T00:00:01+00:00",
        commands=[command],
        execution_note="test",
    )
    assert verify_evidence_bundle(verified_report, [command]) is True
    command["stdout"] = "tampered output"
    assert verify_evidence_bundle(verified_report, [command]) is False


def test_python_ast_scanner_reports_unsafe_patterns_without_execution():
    from cyber_executor.cases.python_sast.analyze_source import analyze_source

    report = analyze_source(
        "import subprocess\n"
        "import pickle\n"
        "import hashlib\n"
        "import requests\n"
        "API_TOKEN = 'training-secret'\n"
        "subprocess.run('echo x', shell=True)\n"
        "pickle.loads(blob)\n"
        "hashlib.md5(data)\n"
        "requests.get(url, verify=False)\n",
        "unit_fixture.py",
    )
    rules = {finding["rule_id"] for finding in report["findings"]}
    assert {"PYSEC002", "PYSEC003", "PYSEC005", "PYSEC006", "PYSEC007"} <= rules
    assert report["execution"].startswith("source parsed as AST")


def test_webgoat_lab_probe_uses_only_the_fixed_private_target(monkeypatch):
    import subprocess

    monkeypatch.setattr(
        "cyber_executor.app.subprocess.run",
        lambda argv, **kwargs: subprocess.CompletedProcess(
            args=argv,
            returncode=0,
            stdout='{"target":"lab:webgoat-01","http_status":302,"ready":true}',
            stderr="",
        ),
    )
    result = __import__("cyber_executor.app", fromlist=["execute_lab_scenario"]).execute_lab_scenario(
        "webgoat_lab_readiness", "test-user"
    )
    assert result["target_id"] == "lab:webgoat-01"
    assert result["commands"][0]["exit_code"] == 0
    assert result["evidence_report"]["target_id"] == "lab:webgoat-01"


def test_soc_correlation_opens_incident_when_repeated_failures_are_followed_by_success():
    from cyber_executor.cases.log_detection.analyze_auth import analyze_auth_log

    sample = (
        "Jan 02 10:00:01 host sshd[1]: Failed password for admin from 203.0.113.8 port 22 ssh2\n"
        "Jan 02 10:00:02 host sshd[2]: Failed password for admin from 203.0.113.8 port 22 ssh2\n"
        "Jan 02 10:00:03 host sshd[3]: Failed password for admin from 203.0.113.8 port 22 ssh2\n"
        "Jan 02 10:00:04 host sshd[4]: Accepted publickey for admin from 203.0.113.8 port 22 ssh2\n"
    )
    result = analyze_auth_log(sample)
    replay = analyze_auth_log(sample)
    rule_ids = {finding["rule_id"] for finding in result["findings"]}
    assert rule_ids == {"AUTH-BRUTEFORCE-001", "AUTH-FAILURE-THEN-SUCCESS-002"}
    incident = next(item for item in result["incident_candidates"] if item["rule_id"] == "AUTH-FAILURE-THEN-SUCCESS-002")
    assert incident["status"] == "open_for_review"
    assert incident["automation_performed"] is False
    assert len(incident["related_event_ids"]) == 4
    assert result["timeline"][0]["timestamp_raw"] == "Jan 02 10:00:01"
    assert result["timeline"][0]["event_id"] == replay["timeline"][0]["event_id"]


def test_offline_worker_records_os_error_as_failed_evidence(monkeypatch):
    from cyber_executor.app import execute_scenario
    from cyber_executor.evidence import verify_evidence_bundle

    monkeypatch.setattr("cyber_executor.app.shutil.which", lambda executable: f"/usr/bin/{executable}")

    def fail_run(*args, **kwargs):
        raise OSError("simulated process launch failure")

    monkeypatch.setattr("cyber_executor.app.subprocess.run", fail_run)
    result = execute_scenario("soc_auth_timeline", "test-user")
    assert result["status"] == "failed"
    assert result["execution_ok"] is False
    assert verify_evidence_bundle(result["evidence_report"], result["commands"]) is True


def test_soc_success_before_failure_burst_does_not_trigger_success_after_fail_rule():
    from cyber_executor.cases.log_detection.analyze_auth import analyze_auth_log

    result = analyze_auth_log(
        "Jan 02 10:00:00 host sshd[1]: Accepted publickey for admin from 203.0.113.9 port 22 ssh2\\n"
        "Jan 02 10:00:01 host sshd[2]: Failed password for admin from 203.0.113.9 port 22 ssh2\\n"
        "Jan 02 10:00:02 host sshd[3]: Failed password for admin from 203.0.113.9 port 22 ssh2\\n"
        "Jan 02 10:00:03 host sshd[4]: Failed password for admin from 203.0.113.9 port 22 ssh2\\n"
    )
    assert [finding["rule_id"] for finding in result["findings"]] == ["AUTH-BRUTEFORCE-001"]
    assert result["findings"][0]["successful_attempts"] == 0
