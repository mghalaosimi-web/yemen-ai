import unittest
from unittest.mock import patch

from backend.services.external_research import ExternalResearchAgent


class ExternalResearchSelectionTests(unittest.TestCase):
    def test_only_connectors_selected_by_gemini_are_called(self):
        agent = ExternalResearchAgent()
        plan = {"use_external": True, "connectors": ["openalex"], "query": "test query", "max_sources": 3}
        with patch("backend.services.external_research._search_openalex", return_value=[{
            "source": "openalex", "title": "Paper", "url": "https://example.org/paper", "snippet": "Abstract"
        }]) as openalex, patch("backend.services.external_research._search_wikipedia") as wikipedia, patch(
            "backend.services.external_research._search_arxiv"
        ) as arxiv, patch("backend.services.external_research._search_crossref") as crossref:
            _, sources = agent.gather("test question", plan=plan)
        openalex.assert_called_once_with("test query")
        wikipedia.assert_not_called()
        arxiv.assert_not_called()
        crossref.assert_not_called()
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["connector_selected_by"], "Gemini")

    def test_disabled_plan_does_not_call_any_connector(self):
        agent = ExternalResearchAgent()
        with patch("backend.services.external_research._search_wikipedia") as wikipedia:
            context, sources = agent.gather("test question", plan={"use_external": False, "connectors": []})
        wikipedia.assert_not_called()
        self.assertEqual(context, "")
        self.assertEqual(sources, [])

    def test_connector_allowlist_discards_unknown_connector(self):
        agent = ExternalResearchAgent()
        with patch("backend.services.external_research._search_openalex", return_value=[]) as openalex:
            agent.gather("test question", plan={"use_external": True, "connectors": ["unknown", "openalex"], "query": "q", "max_sources": 2})
        openalex.assert_called_once()


if __name__ == "__main__":
    unittest.main()
