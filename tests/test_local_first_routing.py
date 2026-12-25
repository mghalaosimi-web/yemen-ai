import unittest
from types import SimpleNamespace

from backend.services.response_routing import classify_response_route


class LocalFirstRoutingTests(unittest.TestCase):
    def understanding(self, requires=True, complexity=0.4, task="QUESTION"):
        return SimpleNamespace(requires_retrieval=requires, complexity_score=complexity, task_type=task)

    def test_simple_conversation_never_calls_gemini(self):
        route = classify_response_route(self.understanding(False), 0.0, "السلام عليكم")
        self.assertEqual(route["mode"], "local_simple")
        self.assertFalse(route["use_gemini"])
        self.assertFalse(route["use_external"])

    def test_sufficient_local_knowledge_wins_for_simple_question(self):
        route = classify_response_route(self.understanding(True, 0.35), 0.92, "ما هو RAG؟")
        self.assertEqual(route["mode"], "local_knowledge")
        self.assertFalse(route["use_gemini"])

    def test_insufficient_local_knowledge_escalates_sequentially(self):
        route = classify_response_route(self.understanding(True, 0.4), 0.12, "اشرح مفهوم غير موجود في المعرفة")
        self.assertEqual(route["mode"], "gemini_escalation")
        self.assertTrue(route["use_gemini"])
        self.assertFalse(route["use_external"])

    def test_research_request_escalates_and_allows_gemini_planned_external_research(self):
        route = classify_response_route(self.understanding(True, 0.8), 0.3, "ابحث عن أحدث الدراسات والمصادر")
        self.assertTrue(route["use_gemini"])
        self.assertTrue(route["use_external"])

    def test_gemini_outage_keeps_local_fallback(self):
        route = classify_response_route(self.understanding(True, 0.7), 0.2, "اشرح موضوعاً متقدماً", provider_available=False)
        self.assertEqual(route["mode"], "local_degraded")
        self.assertFalse(route["use_gemini"])
        self.assertFalse(route["use_external"])

    def test_document_scope_is_always_local_and_strict(self):
        route = classify_response_route(self.understanding(True, 0.9), 0.1, "ابحث في الملف", document_id="doc-1")
        self.assertEqual(route["mode"], "document_local")
        self.assertFalse(route["use_gemini"])
        self.assertFalse(route["use_external"])


if __name__ == "__main__":
    unittest.main()
