from fastapi.testclient import TestClient

from cyber_executor.app import app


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
