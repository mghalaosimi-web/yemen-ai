import unittest
from backend.services import tool_runtime


class ToolRuntimeTests(unittest.TestCase):
    def test_catalog_has_capability_groups(self):
        result = tool_runtime.catalog()
        self.assertIn("visualization", result)
        self.assertIn("image_audio", result)
        self.assertIn("automation_documents", result)

    def test_analyze_records_rejects_empty_input(self):
        with self.assertRaises(ValueError):
            tool_runtime.analyze_records([])

    def test_analyze_records_returns_bounded_summary(self):
        result = tool_runtime.analyze_records([{"name": "A", "value": 2}, {"name": "B", "value": 4}])
        self.assertEqual(result["rows"], 2)
        self.assertEqual(result["numeric_summary"]["value"]["mean"], 3.0)

    def test_chart_rejects_unsupported_kind(self):
        with self.assertRaises(ValueError):
            tool_runtime.build_chart([{"x": "a", "y": 1}], "x", "y", "radar")

    def test_chart_returns_plotly_figure_json(self):
        result = tool_runtime.build_chart([{"x": "A", "y": 2}, {"x": "B", "y": 4}], "x", "y", "bar")
        self.assertIn("data", result)
        self.assertIn("layout", result)


    def test_catalog_distinguishes_installed_from_available(self):
        result = tool_runtime.catalog()
        item = result["data_science"]["pandas"]
        self.assertIn("installed", item)
        self.assertIn("available", item)
        self.assertIn("purpose", item)
        self.assertIn("requirements", item)
        self.assertIn(item["status"], {"available", "installed_not_exposed", "not_installed"})

    def test_catalog_documents_automatic_chat_tool_routing(self):
        result = tool_runtime.catalog()
        routing = result["automatic_chat_routing"]
        self.assertTrue(routing["enabled"])
        self.assertIn("tabular_analysis", routing["tools"])
        self.assertFalse(routing["manual_tool_selection_required"])

    def test_ocr_rejects_unsupported_language_before_engine_call(self):
        with self.assertRaises(ValueError):
            tool_runtime.recognize_image(b"not-an-image", "fra")

    def test_chart_supports_all_documented_types(self):
        records = [{"x": "A", "y": 2}, {"x": "B", "y": 4}, {"x": "C", "y": 3}]
        for kind in ("bar", "line", "scatter", "histogram", "box"):
            with self.subTest(kind=kind):
                result = tool_runtime.build_chart(records, "x", "" if kind == "histogram" else "y", kind)
                self.assertIn("data", result)
                self.assertIn("layout", result)

    def test_chart_rejects_missing_columns(self):
        with self.assertRaises(ValueError):
            tool_runtime.build_chart([{"x": "A", "y": 2}], "missing", "y", "bar")

if __name__ == "__main__":
    unittest.main()
