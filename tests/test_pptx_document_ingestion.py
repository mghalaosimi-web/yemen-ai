from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches

from backend.rag.ingest import read_document_pages


def test_pptx_extraction_preserves_slide_numbers_and_table_content(tmp_path):
    presentation = Presentation()
    first = presentation.slides.add_slide(presentation.slide_layouts[5])
    first.shapes.title.text = "مقدمة"
    first.shapes.add_textbox(Inches(1), Inches(2), Inches(5), Inches(1)).text = (
        "Yemen AI document extraction"
    )

    second = presentation.slides.add_slide(presentation.slide_layouts[5])
    second.shapes.title.text = "النتائج"
    table = second.shapes.add_table(
        2, 2, Inches(1), Inches(2), Inches(5), Inches(1)
    ).table
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Rows"
    table.cell(1, 1).text = "100"

    path = tmp_path / "research.pptx"
    presentation.save(path)

    pages = read_document_pages(str(path))

    assert [page for page, _, _ in pages] == [1, 2]
    assert "Yemen AI document extraction" in pages[0][1]
    assert "Metric | Value" in pages[1][1]
    assert "Rows | 100" in pages[1][1]
    assert all(meta["ocr"] is False for _, _, meta in pages)


def test_empty_pptx_is_rejected(tmp_path):
    presentation = Presentation()
    path = tmp_path / "empty.pptx"
    presentation.save(path)

    try:
        read_document_pages(str(path))
    except ValueError as exc:
        assert "no readable text" in str(exc).lower()
    else:
        raise AssertionError("An empty presentation must not be indexed")


def test_chat_document_upload_accepts_pptx(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services.auth_service import create_token

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    slide.shapes.title.text = "Yemen AI"
    slide.shapes.add_textbox(Inches(1), Inches(2), Inches(5), Inches(1)).text = (
        "Uploaded PowerPoint content for grounded questions."
    )
    payload = tmp_path / "chat-upload.pptx"
    presentation.save(payload)

    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('pptx-upload-user', 'user')}"}
    )
    with payload.open("rb") as handle:
        response = client.post(
            "/api/chat/documents",
            files={
                "file": (
                    "chat-upload.pptx",
                    handle,
                    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                )
            },
        )

    assert response.status_code == 200
    result = response.json()
    assert result["filename"] == "chat-upload.pptx"
    assert result["pages"] == 1
    assert result["chunks"] >= 1


def test_xlsx_extraction_preserves_sheet_order_and_rows(tmp_path):
    from openpyxl import Workbook

    workbook = Workbook()
    first = workbook.active
    first.title = "Overview"
    first.append(["Metric", "Value"])
    first.append(["Users", 12])
    second = workbook.create_sheet("Details")
    second.append(["Name", "Status"])
    second.append(["Yemen AI", "Active"])

    path = tmp_path / "research.xlsx"
    workbook.save(path)

    pages = read_document_pages(str(path))

    assert [page for page, _, _ in pages] == [1, 2]
    assert pages[0][2]["sheet"] == "Overview"
    assert pages[1][2]["sheet"] == "Details"
    assert "Metric | Value" in pages[0][1]
    assert "Users | 12" in pages[0][1]
    assert "Yemen AI | Active" in pages[1][1]


def test_chat_document_upload_accepts_xlsx_and_csv(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services.auth_service import create_token

    workbook = Presentation()  # only used to keep this test's module imports stable
    del workbook
    from openpyxl import Workbook

    excel = Workbook()
    sheet = excel.active
    sheet.append(["Metric", "Value"])
    sheet.append(["Sessions", 25])
    xlsx_path = tmp_path / "chat-data.xlsx"
    excel.save(xlsx_path)

    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('table-upload-user', 'user')}"}
    )
    with xlsx_path.open("rb") as handle:
        xlsx_response = client.post(
            "/api/chat/documents",
            files={
                "file": (
                    "chat-data.xlsx",
                    handle,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
    assert xlsx_response.status_code == 200
    assert xlsx_response.json()["pages"] == 1

    csv_response = client.post(
        "/api/chat/documents",
        files={"file": ("chat-data.csv", b"Metric,Value\nSessions,25\n", "text/csv")},
    )
    assert csv_response.status_code == 200
    assert csv_response.json()["pages"] == 1
