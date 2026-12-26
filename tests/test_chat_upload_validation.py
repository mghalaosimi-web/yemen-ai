import zipfile

import pytest
from docx import Document
from openpyxl import Workbook
from pptx import Presentation

from app.api.routes import _validate_chat_document_upload


def test_valid_office_files_pass_signature_and_package_checks(tmp_path):
    docx = Document()
    docx.add_paragraph("Document")
    docx_path = tmp_path / "valid.docx"
    docx.save(docx_path)

    pptx = Presentation()
    slide = pptx.slides.add_slide(pptx.slide_layouts[5])
    slide.shapes.title.text = "Presentation"
    pptx_path = tmp_path / "valid.pptx"
    pptx.save(pptx_path)

    xlsx = Workbook()
    xlsx.active.append(["value"])
    xlsx_path = tmp_path / "valid.xlsx"
    xlsx.save(xlsx_path)

    for path in (docx_path, pptx_path, xlsx_path):
        _validate_chat_document_upload(path, path.suffix)


def test_pdf_requires_pdf_magic_signature(tmp_path):
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"not a PDF")

    with pytest.raises(ValueError, match="PDF signature"):
        _validate_chat_document_upload(path, ".pdf")


def test_text_upload_rejects_binary_null_bytes(tmp_path):
    path = tmp_path / "binary.txt"
    path.write_bytes(b"safe text\\x00hidden")

    with pytest.raises(ValueError, match="null bytes"):
        _validate_chat_document_upload(path, ".txt")


def test_office_upload_rejects_archive_path_traversal(tmp_path):
    path = tmp_path / "unsafe.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
        archive.writestr("../outside.txt", "unsafe")

    with pytest.raises(ValueError, match="unsafe archive path"):
        _validate_chat_document_upload(path, ".docx")


def test_office_upload_rejects_expansion_over_limit(tmp_path):
    path = tmp_path / "oversized.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "x" * (64 * 1024 * 1024 + 1))

    with pytest.raises(ValueError, match="64 MB"):
        _validate_chat_document_upload(path, ".docx")
