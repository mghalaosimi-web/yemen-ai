from unittest.mock import patch

from backend.services.automatic_tool_router import AutomaticToolRouter


SUMMARY = {
    "rows": 2,
    "columns": ["name", "value"],
    "numeric_summary": {
        "value": {"mean": 3.0, "min": 2.0, "max": 4.0}
    },
    "numeric_statistics": {
        "value": {"mean": 3.0, "median": 3.0, "std": 1.41, "min": 2.0, "max": 4.0}
    },
    "duplicate_rows": 1,
    "outlier_summary": {"value": {"count": 1}},
    "missing_values": {"name": 0, "value": 0},
}


def test_markdown_table_is_analyzed_only_after_explicit_arabic_request():
    router = AutomaticToolRouter()
    message = """حلل هذا الجدول:
| الاسم | القيمة |
| --- | ---: |
| أ | ٢ |
| ب | ٤ |
"""
    with patch(
        "backend.services.automatic_tool_router.tool_runtime.analyze_records",
        return_value=SUMMARY,
    ) as analyze:
        result = router.execute(message)

    assert result is not None
    assert result["tool"] == "tabular_analysis"
    assert result["rows"] == 2
    records = analyze.call_args.args[0]
    assert records == [{"الاسم": "أ", "القيمة": 2}, {"الاسم": "ب", "القيمة": 4}]
    assert "المتوسط 3" in result["answer"]
    assert "الوسيط 3" in result["answer"]
    assert "الصفوف المكررة: 1" in result["answer"]
    assert "القيم الشاذة 1" in result["answer"]


def test_csv_code_block_is_parsed_without_executing_user_code():
    router = AutomaticToolRouter()
    message = """Analyze this dataset:
```csv
name,value
A,2
B,4
```
"""
    with patch(
        "backend.services.automatic_tool_router.tool_runtime.analyze_records",
        return_value=SUMMARY,
    ) as analyze:
        result = router.execute(message)

    assert result is not None
    assert analyze.call_args.args[0] == [{"name": "A", "value": 2}, {"name": "B", "value": 4}]
    assert result["answer"].startswith("Analyzed the supplied table locally")


def test_table_without_explicit_analysis_intent_is_not_executed():
    router = AutomaticToolRouter()
    message = """Here is a table:
| name | value |
| --- | --- |
| A | 2 |
| B | 4 |
"""
    with patch("backend.services.automatic_tool_router.tool_runtime.analyze_records") as analyze:
        assert router.execute(message) is None
    analyze.assert_not_called()


def test_analysis_request_without_a_recognized_table_falls_back():
    router = AutomaticToolRouter()
    with patch("backend.services.automatic_tool_router.tool_runtime.analyze_records") as analyze:
        assert router.execute("حلل البيانات الموجودة في هذا النص") is None
    analyze.assert_not_called()


def test_malformed_markdown_table_is_not_executed():
    router = AutomaticToolRouter()
    message = """حلل هذا الجدول:
| name | value |
| --- | --- |
| A | 2 | extra |
"""
    with patch("backend.services.automatic_tool_router.tool_runtime.analyze_records") as analyze:
        assert router.execute(message) is None
    analyze.assert_not_called()
