from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token


def test_global_personal_knowledge_endpoints_reject_regular_users():
    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('isolated-user', 'user')}"}
    )

    for path in (
        "/api/knowledge/domains",
        "/api/knowledge/stats",
        "/api/training/runs",
        "/api/personal-context/status",
    ):
        response = client.get(path)
        assert response.status_code == 403, (path, response.text)


def test_global_personal_knowledge_endpoints_remain_available_to_admins():
    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('knowledge-admin', 'admin')}"}
    )

    for path in (
        "/api/knowledge/domains",
        "/api/knowledge/stats",
        "/api/training/runs",
        "/api/personal-context/status",
    ):
        response = client.get(path)
        assert response.status_code == 200, (path, response.text)
