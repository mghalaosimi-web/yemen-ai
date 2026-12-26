import csv
import io

from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token


def test_export_endpoint_returns_utf8_csv_attachment():
    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('export-format-user', 'user')}"}
    )

    response = client.post(
        "/api/export/content",
        json={"format": "csv", "title": "ملخص", "content": "الأول\nSecond"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "yemen-ai-export.csv" in response.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8"))))
    assert rows == [["content"], ["الأول"], ["Second"]]


def test_export_endpoint_rejects_unknown_format():
    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('export-format-user-2', 'user')}"}
    )

    response = client.post(
        "/api/export/content",
        json={"format": "unknown", "title": "Report", "content": "Body"},
    )

    assert response.status_code == 400
