from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token


client = TestClient(app)


def _owner_cookies():
    return {"yemen_ai_token": create_token("cyber_owner_test", "admin")}


def test_execution_catalog_requires_cyber_access():
    assert client.get("/api/cyber/execution/scenarios").status_code == 401
    response = client.get("/api/cyber/execution/scenarios", cookies=_owner_cookies())
    assert response.status_code == 200
    scenarios = response.json()["scenarios"]
    assert {item["scenario_id"] for item in scenarios} == {
        "python_sast_basics",
        "python_sast_extended",
        "linux_permissions_basics",
        "log_detection_bruteforce",
        "soc_auth_timeline",
        "soc_web_attack_triage",
        "webgoat_lab_readiness",
        "webgoat_lesson_catalog_probe",
        "webgoat_auth_lesson_probe",
        "juice_shop_guided_sqli",
        "juice_shop_rest_security_audit",
        "juice_shop_guided_xss",
    }
    assert {item["execution_mode"] for item in scenarios} == {"offline_worker", "isolated_lab"}


def test_execution_requires_confirmation_and_fails_closed_without_worker(monkeypatch):
    monkeypatch.delenv("CYBER_EXECUTOR_URL", raising=False)
    monkeypatch.delenv("CYBER_EXECUTOR_TOKEN", raising=False)
    cookies = _owner_cookies()

    unconfirmed = client.post(
        "/api/cyber/execution/run",
        cookies=cookies,
        json={"scenario_id": "python_sast_basics", "confirm": False},
    )
    assert unconfirmed.status_code == 400

    unavailable = client.post(
        "/api/cyber/execution/run",
        cookies=cookies,
        json={"scenario_id": "python_sast_basics", "confirm": True},
    )
    assert unavailable.status_code == 503
    assert "no command was run" in unavailable.json()["detail"]


def test_execution_api_rejects_unknown_and_fails_closed_for_unconfigured_active_lab(monkeypatch):
    cookies = _owner_cookies()
    unknown = client.post(
        "/api/cyber/execution/run",
        cookies=cookies,
        json={"scenario_id": "arbitrary_shell", "confirm": True},
    )
    assert unknown.status_code == 404
    monkeypatch.delenv("CYBER_EXECUTOR_URL", raising=False)
    monkeypatch.delenv("CYBER_EXECUTOR_TOKEN", raising=False)
    unconfirmed_active = client.post(
        "/api/cyber/execution/run",
        cookies=cookies,
        json={"scenario_id": "juice_shop_guided_sqli", "confirm": False},
    )
    assert unconfirmed_active.status_code == 400
    active_unavailable = client.post(
        "/api/cyber/execution/run",
        cookies=cookies,
        json={"scenario_id": "juice_shop_guided_sqli", "confirm": True},
    )
    assert active_unavailable.status_code == 503
    assert "no command was run" in active_unavailable.json()["detail"]


def test_academy_paths_require_cyber_access_and_hide_answer_keys():
    assert client.get("/api/cyber/academy/paths").status_code == 401
    response = client.get("/api/cyber/academy/paths", cookies=_owner_cookies())
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert len(paths) == 4
    assert all(
        "answer" not in question
        for path in paths
        for module in path["modules"]
        for question in module["questions"]
    )


def test_academy_assessment_endpoint_grades_and_validates_submission():
    cookies = _owner_cookies()
    response = client.post(
        "/api/cyber/academy/assessments/grade",
        cookies=cookies,
        json={
            "path_id": "foundations",
            "module_id": "linux_permissions",
            "answers": {"f1": 0, "f2": 1, "f3": 1},
        },
    )
    assert response.status_code == 200
    assert response.json()["quiz_passed"] is True
    assert response.json()["passed"] is False
    assert response.json()["practical_completed"] is False
    assert response.json()["practical_missing"] == ["linux_permissions_basics"]
    assert response.json()["score_percent"] == 100

    invalid = client.post(
        "/api/cyber/academy/assessments/grade",
        cookies=cookies,
        json={
            "path_id": "foundations",
            "module_id": "linux_permissions",
            "answers": {"not-a-question": 0},
        },
    )
    assert invalid.status_code == 422


def test_academy_attempts_are_persisted_and_scoped_to_the_authenticated_user():
    cookies = _owner_cookies()
    graded = client.post(
        "/api/cyber/academy/assessments/grade",
        cookies=cookies,
        json={
            "path_id": "foundations",
            "module_id": "linux_permissions",
            "answers": {"f1": 0, "f2": 1, "f3": 1},
        },
    )
    assert graded.status_code == 200
    own_progress = client.get("/api/cyber/academy/progress", cookies=cookies)
    assert own_progress.status_code == 200
    assert own_progress.json()["total_attempts"] >= 1
    assert any(
        attempt["attempt_id"] == graded.json()["attempt_id"]
        for attempt in own_progress.json()["attempts"]
    )

    other_admin = {"yemen_ai_token": create_token("another_admin_user", "admin")}
    other_progress = client.get("/api/cyber/academy/progress", cookies=other_admin)
    assert other_progress.status_code == 200
    assert all(
        attempt["attempt_id"] != graded.json()["attempt_id"]
        for attempt in other_progress.json()["attempts"]
    )


def test_execution_reports_are_persisted_and_scoped_to_the_authenticated_user(monkeypatch):
    import hashlib
    import uuid

    from app.api import cybersecurity
    from cyber_executor.evidence import build_evidence_report

    job_id = uuid.uuid4().hex
    commands = [{
        "tool": "SOC",
        "exit_code": 0,
        "status": "completed",
        "duration_ms": 5,
        "stdout": "{}",
        "stderr": "",
        "output_sha256": hashlib.sha256(b"{}\n").hexdigest(),
        "output_truncated": False,
    }]
    evidence = build_evidence_report(
        job_id=job_id,
        scenario_id="soc_auth_timeline",
        actor_id="cyber_owner_test",
        target_id=None,
        status="completed",
        started_at="2027-01-01T00:00:00+00:00",
        completed_at="2027-01-01T00:00:01+00:00",
        commands=commands,
        execution_note="test",
    )
    worker_result = {
        "job_id": job_id,
        "scenario_id": "soc_auth_timeline",
        "status": "completed",
        "execution_ok": True,
        "started_at": evidence["started_at"],
        "completed_at": evidence["completed_at"],
        "commands": commands,
        "evidence_sha256": evidence["evidence_sha256"],
        "evidence_report": evidence,
        "execution_note": "test",
    }
    monkeypatch.setattr(cybersecurity, "run_offline_scenario", lambda **kwargs: worker_result)
    response = client.post(
        "/api/cyber/execution/run",
        cookies=_owner_cookies(),
        json={"scenario_id": "soc_auth_timeline", "confirm": True},
    )
    assert response.status_code == 200

    own_list = client.get("/api/cyber/execution/reports", cookies=_owner_cookies())
    assert own_list.status_code == 200
    assert any(item["job_id"] == job_id for item in own_list.json()["reports"])

    own_detail = client.get("/api/cyber/execution/reports/" + job_id, cookies=_owner_cookies())
    assert own_detail.status_code == 200
    assert own_detail.json()["commands"][0]["stdout"] == "{}"
    assert own_detail.json()["integrity_verified"] is True

    other_admin = {"yemen_ai_token": create_token("another_report_admin", "admin")}
    foreign_detail = client.get("/api/cyber/execution/reports/" + job_id, cookies=other_admin)
    assert foreign_detail.status_code == 404


def test_academy_module_completes_only_after_required_practical_scenario(monkeypatch):
    import hashlib
    import uuid

    from app.api import cybersecurity
    from cyber_executor.evidence import build_evidence_report

    cookies = {"yemen_ai_token": create_token("practical_student", "admin")}
    job_id = uuid.uuid4().hex
    commands = [{
        "tool": "stat",
        "exit_code": 0,
        "status": "completed",
        "duration_ms": 5,
        "stdout": "ok",
        "stderr": "",
        "output_sha256": hashlib.sha256(b"ok\n").hexdigest(),
        "output_truncated": False,
    }]
    evidence = build_evidence_report(
        job_id=job_id,
        scenario_id="linux_permissions_basics",
        actor_id="practical_student",
        target_id=None,
        status="completed",
        started_at="2027-01-01T00:00:00+00:00",
        completed_at="2027-01-01T00:00:01+00:00",
        commands=commands,
        execution_note="test",
    )
    worker_result = {
        "job_id": job_id,
        "scenario_id": "linux_permissions_basics",
        "status": "completed",
        "execution_ok": True,
        "started_at": evidence["started_at"],
        "completed_at": evidence["completed_at"],
        "commands": commands,
        "evidence_sha256": evidence["evidence_sha256"],
        "evidence_report": evidence,
        "execution_note": "test",
    }
    monkeypatch.setattr(cybersecurity, "run_offline_scenario", lambda **kwargs: worker_result)
    executed = client.post(
        "/api/cyber/execution/run",
        cookies=cookies,
        json={"scenario_id": "linux_permissions_basics", "confirm": True},
    )
    assert executed.status_code == 200

    graded = client.post(
        "/api/cyber/academy/assessments/grade",
        cookies=cookies,
        json={
            "path_id": "foundations",
            "module_id": "linux_permissions",
            "answers": {"f1": 0, "f2": 1, "f3": 1},
        },
    )
    assert graded.status_code == 200
    assert graded.json()["quiz_passed"] is True
    assert graded.json()["practical_completed"] is True
    assert graded.json()["passed"] is True


