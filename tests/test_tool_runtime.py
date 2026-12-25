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
            tool_runtime.build_chart([{"x": "a", "y": 1}], "x", "y", "pie")

    def test_chart_returns_plotly_figure_json(self):
        result = tool_runtime.build_chart([{"x": "A", "y": 2}, {"x": "B", "y": 4}], "x", "y", "bar")
        self.assertIn("data", result)
        self.assertIn("layout", result)


if __name__ == "__main__":
    unittest.main()
