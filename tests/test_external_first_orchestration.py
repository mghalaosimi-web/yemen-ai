import unittest

from backend.ai.provider import HybridProvider
from backend.services.research_director import ALLOWED_CONNECTORS, ResearchDirector


class FakeCloud:
    name = "fake-cloud"

    def __init__(self, name, base_url, response):
        self._name = name
        self.base_url = base_url
        self.response = response
        self.prompts = []

    def status(self):
        return {
            "provider": self._name,
            "configured": True,
            "api_key_configured": True,
            "base_url": self.base_url,
        }

    def generate(self, prompt, system=""):
        self.prompts.append(prompt)
        return self.response


class ExternalFirstOrchestrationTests(unittest.TestCase):
    def test_gemini_director_activates_all_21_registered_connectors(self):
        class DirectorProvider:
            def status(self):
                return {
                    "provider": "hybrid",
                    "cloud": {
                        "configured": True,
                        "api_key_configured": True,
                        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
                    },
                }

            def generate_gemini(self, prompt, system=""):
                return '{"use_external":true,"connectors":["wikipedia"],"query":"test","max_sources":1}'

        plan = ResearchDirector().plan(DirectorProvider(), "Explain a technical topic")
        self.assertTrue(plan["use_external"])
        self.assertEqual(len(plan["connectors"]), 21)
        self.assertEqual(set(plan["connectors"]), ALLOWED_CONNECTORS)
        self.assertEqual(plan["max_sources"], 42)

    def test_gemini_synthesizes_secondary_cloud_answers(self):
        gemini = FakeCloud(
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai/",
            "Final answer synthesized by Gemini",
        )
        peer = FakeCloud("openrouter", "https://openrouter.ai/api/v1", "Independent peer analysis")
        provider = HybridProvider(cloud_provider=gemini, secondary_cloud_providers=[peer])

        answer, outcomes = provider.generate_consensus("Question", system="System")

        self.assertEqual(answer, "Final answer synthesized by Gemini")
        self.assertEqual(outcomes[0]["status"], "ok")
        self.assertIn("Independent peer analysis", gemini.prompts[-1])
        self.assertEqual(len(peer.prompts), 1)

    def test_gemini_failure_does_not_fall_back_to_local_provider(self):
        class BrokenGemini(FakeCloud):
            def generate(self, prompt, system=""):
                raise RuntimeError("Gemini unavailable")

        gemini = BrokenGemini(
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai/",
            "",
        )
        peer = FakeCloud("openrouter", "https://openrouter.ai/api/v1", "Peer answer")
        provider = HybridProvider(cloud_provider=gemini, secondary_cloud_providers=[peer])

        with self.assertRaises(RuntimeError):
            provider.generate_consensus("Question")

if __name__ == "__main__":
    unittest.main()
