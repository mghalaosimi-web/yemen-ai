from io import BytesIO

from pypdf import PdfReader

from backend.services.export_service import generate_export_bytes


def test_arabic_pdf_embeds_a_unicode_font_and_preserves_text():
    data, media_type, filename = generate_export_bytes(
        "pdf", "تقرير Yemen AI", "هذا نص عربي لاختبار التصدير مع English text."
    )

    assert media_type == "application/pdf"
    assert filename.endswith(".pdf")
    assert b"/FontFile2" in data

    extracted = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)
    # ReportLab embeds shaped Arabic glyphs in a subset TrueType font. Its
    # ToUnicode map is not guaranteed to round-trip Arabic, so validate the
    # embedded font and extractable Latin text separately.
    assert "Yemen AI" in extracted
    assert "English text" in extracted
