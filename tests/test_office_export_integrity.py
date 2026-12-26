from io import BytesIO

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

from backend.services.export_service import generate_export_bytes


def test_docx_export_is_valid_editable_and_rtl():
    data, media_type, filename = generate_export_bytes(
        "docx", "تقرير اليمن", "النتائج العربية\nEnglish result"
    )
    document = Document(BytesIO(data))

    assert media_type.startswith("application/vnd.openxmlformats-officedocument.wordprocessingml")
    assert filename.endswith(".docx")
    assert document.paragraphs[0].text == "تقرير اليمن"
    assert document.paragraphs[1].text == "النتائج العربية"
    assert "w:bidi" in document.paragraphs[0]._p.xml
    assert "w:rtl" in document.paragraphs[1]._p.xml


def test_xlsx_export_is_valid_and_uses_right_to_left_sheet_alignment():
    data, media_type, filename = generate_export_bytes(
        "xlsx", "تقرير اليمن", "النتيجة الأولى\nEnglish result"
    )
    workbook = load_workbook(BytesIO(data), data_only=True)
    sheet = workbook.active

    assert media_type.startswith("application/vnd.openxmlformats-officedocument.spreadsheetml")
    assert filename.endswith(".xlsx")
    assert sheet.sheet_view.rightToLeft is True
    assert sheet["A1"].value == "العنوان"
    assert sheet["B1"].value == "تقرير اليمن"
    assert sheet["B1"].alignment.horizontal == "right"
    assert sheet["B3"].value == "English result"
    workbook.close()


def test_pptx_export_is_valid_and_marks_slide_text_as_rtl():
    data, media_type, filename = generate_export_bytes(
        "pptx", "تقرير اليمن", "النتيجة الأولى\nEnglish result"
    )
    presentation = Presentation(BytesIO(data))
    slide = presentation.slides[0]
    title = slide.shapes.title.text_frame
    body = slide.placeholders[1].text_frame

    assert media_type.startswith("application/vnd.openxmlformats-officedocument.presentationml")
    assert filename.endswith(".pptx")
    assert len(presentation.slides) == 1
    assert slide.shapes.title.text == "تقرير اليمن"
    assert "النتيجة الأولى" in body.text
    assert title._txBody.bodyPr.get("rtlCol") == "1"
    assert title.paragraphs[0]._p.pPr.get("rtl") == "1"
    assert body.paragraphs[0]._p.pPr.get("rtl") == "1"
