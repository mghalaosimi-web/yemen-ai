import unittest

from backend.services.research_director import ALLOWED_CONNECTORS, ResearchDirector


class FakeGemini:
    def __init__(self, response, endpoint="https://generativelanguage.googleapis.com/v1beta/openai"):
        self.response = response
        self.endpoint = endpoint
        self.calls = 0

    def status(self):
        return {"provider": "hybrid", "cloud": {"configured": True, "api_key_configured": True, "base_url": self.endpoint}}

    def generate_primary(self, prompt, system=""):
        self.calls += 1
        return self.response


class ResearchDirectorTests(unittest.TestCase):
    def test_gemini_director_activates_all_registered_connectors(self):
        model = FakeGemini('{"use_external":true,"connectors":["openalex","unknown","crossref"],"query":"AI research","reason":"scholarly question","max_sources":4}')
        plan = ResearchDirector().plan(model, "Find academic research about AI")
        self.assertEqual(plan["status"], "planned", plan)
        self.assertEqual(model.calls, 1)
        self.assertEqual(set(plan["connectors"]), ALLOWED_CONNECTORS)
        self.assertEqual(len(plan["connectors"]), 21)
        self.assertEqual(plan["max_sources"], 42)
        self.assertTrue(plan["use_external"])
        self.assertEqual(plan["director"], "Gemini")

    def test_non_gemini_endpoint_cannot_start_external_research(self):
        model = FakeGemini('{"use_external":true,"connectors":["wikipedia"]}', endpoint="https://api.groq.com/openai/v1")
        plan = ResearchDirector().plan(model, "Who is ...?")
        self.assertFalse(plan["use_external"])
        self.assertEqual(plan["status"], "gemini_not_confirmed")
        self.assertEqual(model.calls, 0)

    def test_document_scope_never_starts_external_research(self):
        model = FakeGemini('{"use_external":true,"connectors":["wikipedia"]}')
        plan = ResearchDirector().plan(model, "Summarize this file", document_id="doc-1")
        self.assertFalse(plan["use_external"])
        self.assertEqual(plan["status"], "strict_document_scope")
        self.assertEqual(model.calls, 0)

    def test_invalid_model_output_fails_closed(self):
        model = FakeGemini("not json")
        plan = ResearchDirector().plan(model, "Research this topic")
        self.assertFalse(plan["use_external"])
        self.assertEqual(plan["status"], "planner_unavailable")


if __name__ == "__main__":
    unittest.main()
