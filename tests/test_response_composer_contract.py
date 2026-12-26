from pathlib import Path


def test_response_composer_renders_safe_responsive_markdown_tables():
    root = Path(__file__).resolve().parents[1]
    javascript = (root / "app/static/js/portal-v2.js").read_text(encoding="utf-8")
    stylesheet = (root / "app/static/css/components.css").read_text(encoding="utf-8")

    assert "msg-table-wrap" in javascript
    assert "esc(cell)" in javascript
    assert "rows.length < 200" in javascript
    assert "@@TABLEBLOCK_" in javascript
    assert "@@(?:CODE|TABLE)BLOCK_" in javascript
    assert ".msg-table-wrap" in stylesheet
    assert "overflow-x: auto" in stylesheet
