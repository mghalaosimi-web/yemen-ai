from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.main import app
from app.services.auth_service import create_token


def make_client():
    client = TestClient(app)
    client.headers.update({"Authorization": f"Bearer {create_token('tools-e2e-user', 'user')}"})
    return client


def test_csv_upload_analysis_reports_statistics_and_missing_values():
    client = make_client()
    response = client.post(
        "/api/tools/analyze-file",
        files={"file": ("sample.csv", b"name,value\nA,1\nB,\nC,3\n", "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["rows"] == 3
    assert result["columns"] == ["name", "value"]
    assert result["missing_values"]["value"] == 1
    assert result["numeric_summary"]["value"]["mean"] == 2.0


def test_xlsx_upload_analysis_reads_workbook():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["category", "amount"])
    sheet.append(["A", 5])
    sheet.append(["B", 9])
    payload = BytesIO()
    workbook.save(payload)
    client = make_client()
    response = client.post(
        "/api/tools/analyze-file",
        files={"file": ("sample.xlsx", payload.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert response.status_code == 200
    assert response.json()["rows"] == 2
    assert response.json()["numeric_summary"]["amount"]["mean"] == 7.0


def test_csv_upload_can_generate_interactive_chart():
    client = make_client()
    response = client.post(
        "/api/tools/chart-file",
        data={"x": "category", "y": "amount", "kind": "line"},
        files={"file": ("sample.csv", b"category,amount\nA,2\nB,4\n", "text/csv")},
    )
    assert response.status_code == 200
    assert response.json()["chart"]["data"]
    assert response.json()["chart"]["layout"]


def test_table_upload_rejects_unsupported_extension():
    client = make_client()
    response = client.post(
        "/api/tools/analyze-file",
        files={"file": ("payload.exe", b"not a table", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_table_upload_rejects_more_than_fifty_columns():
    header = ",".join(f"c{i}" for i in range(51))
    row = ",".join("1" for _ in range(51))
    client = make_client()
    response = client.post(
        "/api/tools/analyze-file",
        files={"file": ("wide.csv", f"{header}\n{row}\n".encode(), "text/csv")},
    )
    assert response.status_code == 422
    assert "Maximum columns" in response.json()["detail"]


def test_table_upload_reports_real_row_truncation():
    rows = "name,value\n" + "".join(f"item{i},{i}\n" for i in range(10001))
    client = make_client()
    response = client.post(
        "/api/tools/analyze-file",
        files={"file": ("large.csv", rows.encode(), "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["rows"] == 10000
    assert result["truncated_to_10000_rows"] is True


def test_ocr_rejects_unsupported_media_type_and_corrupt_image():
    client = make_client()
    unsupported = client.post(
        "/api/tools/ocr",
        files={"file": ("payload.pdf", b"pdf", "application/pdf")},
    )
    corrupt = client.post(
        "/api/tools/ocr",
        files={"file": ("broken.png", b"not an image", "image/png")},
    )
    assert unsupported.status_code == 415
    assert corrupt.status_code == 422


def test_csv_upload_can_generate_pie_chart():
    client = make_client()
    response = client.post(
        "/api/tools/chart-file",
        data={"x": "category", "y": "amount", "kind": "pie"},
        files={
            "file": (
                "sample.csv",
                b"category,amount\nA,2\nB,4\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["chart"]["data"][0]["type"] == "pie"


def test_table_upload_at_exact_row_limit_is_not_reported_as_truncated():
    rows = "value\n" + "".join(f"{i}\n" for i in range(10000))
    client = make_client()
    response = client.post(
        "/api/tools/analyze-file",
        files={"file": ("exact-limit.csv", rows.encode(), "text/csv")},
    )

    assert response.status_code == 200
    assert response.json()["rows"] == 10000
    assert response.json()["truncated_to_10000_rows"] is False


def test_capability_registry_reports_real_routes_status_and_access():
    client = make_client()
    response = client.get("/api/tools/registry")

    assert response.status_code == 200
    registry = response.json()
    tools = {item["name"]: item for item in registry["tools"]}
    assert {
        "AVAILABLE",
        "UNAVAILABLE",
        "NOT_INSTALLED",
        "NOT_CONFIGURED",
        "UNSUPPORTED",
        "API_ONLY",
        "AUTOMATICALLY_ROUTABLE",
    } == set(registry["status_values"])
    assert tools["analyze_file"]["method"] == "POST /api/tools/analyze-file"
    assert tools["analyze_file"]["permission"] == "authenticated"
    assert tools["analyze_file"]["automatically_routable"] is True
    from app.core.config import MAX_MESSAGE_CHARS
    assert tools["inline_table_analysis"]["limits"]["message_characters"] == MAX_MESSAGE_CHARS
    assert "openpyxl for XLSX" in tools["chart_file"]["dependencies"]
    assert tools["arbitrary_python_execution"]["status"] == "UNSUPPORTED"
