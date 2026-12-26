import csv
import io

from backend.services.export_service import generate_export_bytes


def test_csv_export_preserves_each_content_line():
    data, media_type, filename = generate_export_bytes(
        "csv", "ملخص", "السطر الأول\nSecond line"
    )

    rows = list(csv.reader(io.StringIO(data.decode("utf-8"))))
    assert media_type == "text/csv; charset=utf-8"
    assert filename.endswith(".csv")
    assert rows == [["content"], ["السطر الأول"], ["Second line"]]


def test_markdown_export_includes_title_and_content():
    data, media_type, filename = generate_export_bytes(
        "markdown", "تقرير", "## النتائج\nتم التحقق."
    )

    assert media_type == "text/markdown; charset=utf-8"
    assert filename.endswith(".md")
    assert data.decode("utf-8") == "# تقرير\n\n## النتائج\nتم التحقق."


def test_text_export_includes_title_and_content():
    data, media_type, filename = generate_export_bytes(
        "txt", "Report", "First line\nSecond line"
    )

    assert media_type == "text/plain; charset=utf-8"
    assert filename.endswith(".txt")
    assert data.decode("utf-8") == "Report\n\nFirst line\nSecond line"


def test_export_rejects_unknown_format():
    try:
        generate_export_bytes("exe", "Report", "content")
    except ValueError as exc:
        assert "Unsupported export format" in str(exc)
    else:
        raise AssertionError("Unsupported export format must be rejected")
