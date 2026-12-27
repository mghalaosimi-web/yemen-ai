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

    def test_new_free_connectors_are_registered_and_selectable(self):
        agent = ExternalResearchAgent()
        expected = {"semantic_scholar", "europe_pmc", "wikidata", "open_library", "stackoverflow", "world_bank"}
        self.assertTrue(expected.issubset(set(agent.capabilities()["connectors"])))
        with patch("backend.services.external_research._search_world_bank", return_value=[{
            "source": "world_bank", "title": "Education project", "url": "https://projects.worldbank.org/example", "snippet": "Project metadata"
        }]) as world_bank:
            _, sources = agent.gather("education policy", plan={
                "use_external": True, "connectors": ["world_bank"], "query": "education policy", "max_sources": 12
            })
        world_bank.assert_called_once_with("education policy")
        self.assertEqual(sources[0]["source"], "world_bank")

    def test_all_new_connectors_are_executed_when_selected(self):
        agent = ExternalResearchAgent()
        cases = {
            "semantic_scholar": "_search_semantic_scholar",
            "europe_pmc": "_search_europe_pmc",
            "wikidata": "_search_wikidata",
            "open_library": "_search_open_library",
            "stackoverflow": "_search_stackexchange",
            "world_bank": "_search_world_bank",
        }
        for connector, function_name in cases.items():
            with self.subTest(connector=connector):
                with patch(f"backend.services.external_research.{function_name}", return_value=[{
                    "source": connector, "title": "Result", "url": "https://example.org/result", "snippet": "Evidence"
                }]) as search:
                    _, sources, outcomes = agent.gather_with_report("test query", plan={
                        "use_external": True, "connectors": [connector],
                        "query": "test query", "max_sources": 12,
                    })
                search.assert_called_once_with("test query")
                self.assertEqual(sources[0]["source"], connector)
                self.assertEqual(outcomes[0]["status"], "ok")

    def test_ten_additional_public_connectors_are_registered_and_executed(self):
        agent = ExternalResearchAgent()
        cases = {
            "pubmed": "_search_pubmed",
            "pubchem": "_search_pubchem",
            "clinical_trials": "_search_clinical_trials",
            "internet_archive": "_search_internet_archive",
            "library_of_congress": "_search_library_of_congress",
            "hacker_news": "_search_hacker_news",
            "gdelt": "_search_gdelt",
            "gbif": "_search_gbif",
            "inaturalist": "_search_inaturalist",
            "github_repositories": "_search_github_repositories",
        }
        self.assertTrue(set(cases).issubset(set(agent.capabilities()["connectors"])))
        for connector, function_name in cases.items():
            with self.subTest(connector=connector):
                with patch(f"backend.services.external_research.{function_name}", return_value=[{
                    "source": connector, "title": "Result", "url": "https://example.org/result", "snippet": "Evidence"
                }]) as search:
                    _, sources, outcomes = agent.gather_with_report("test query", plan={
                        "use_external": True, "connectors": [connector],
                        "query": "test query", "max_sources": 12,
                    })
                search.assert_called_once_with("test query")
                self.assertEqual(sources[0]["source"], connector)
                self.assertEqual(outcomes[0]["status"], "ok")


    def test_web_search_results_are_opened_before_being_returned_as_evidence(self):
        agent = ExternalResearchAgent()
        search_result = {
            "source": "web_search_result",
            "title": "OWASP Input Validation Cheat Sheet",
            "url": "https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html",
            "snippet": "Search excerpt",
            "content_inspected": False,
        }
        inspected_page = {
            "source": "web_url",
            "title": "OWASP Input Validation Cheat Sheet",
            "url": search_result["url"],
            "snippet": "Validate all input at the earliest opportunity.",
            "content_inspected": True,
            "content_hash": "test-hash",
        }
        with patch("backend.services.external_research._search_web", return_value=[search_result]) as search, patch(
            "backend.services.external_research._fetch_url_text", return_value=inspected_page
        ) as reader:
            context, sources, outcomes = agent.gather_with_report("Search OWASP", plan={
                "use_external": True, "connectors": ["web_search"], "query": "OWASP Input Validation", "max_sources": 2
            })
        search.assert_called_once_with("OWASP Input Validation")
        reader.assert_called_once_with(search_result["url"], max_chars=5000)
        self.assertEqual(len(sources), 1)
        self.assertTrue(sources[0]["content_inspected"])
        self.assertIn("Validate all input", context)
        self.assertEqual([item["connector"] for item in outcomes], ["web_search", "url_reader"])
        self.assertEqual(outcomes[1]["status"], "ok")

    def test_web_search_failure_returns_no_sources_and_does_not_open_pages(self):
        agent = ExternalResearchAgent()
        with patch("backend.services.external_research._search_web", return_value=[]) as search, patch(
            "backend.services.external_research._fetch_url_text"
        ) as reader:
            context, sources, outcomes = agent.gather_with_report("Search OWASP", plan={
                "use_external": True, "connectors": ["web_search"], "query": "OWASP Input Validation", "max_sources": 2
            })
        search.assert_called_once_with("OWASP Input Validation")
        reader.assert_not_called()
        self.assertEqual(context, "")
        self.assertEqual(sources, [])
        self.assertEqual(outcomes[0]["status"], "empty")
        self.assertEqual(outcomes[0]["item_count"], 0)

    def test_selected_search_and_domain_connector_both_execute(self):
        agent = ExternalResearchAgent()
        with patch("backend.services.external_research._search_web", return_value=[]) as web_search, patch(
            "backend.services.external_research._search_openalex", return_value=[{
                "source": "openalex", "title": "Validation research", "url": "https://example.org/paper",
                "snippet": "Research abstract",
            }]
        ) as openalex:
            _, sources, outcomes = agent.gather_with_report("Search technical sources", plan={
                "use_external": True,
                "connectors": ["web_search", "openalex"],
                "query": "input validation",
                "max_sources": 4,
            })
        web_search.assert_called_once_with("input validation")
        openalex.assert_called_once_with("input validation")
        self.assertEqual(len(sources), 1)
        self.assertEqual({item["connector"] for item in outcomes}, {"web_search", "openalex"})
        self.assertEqual(sources[0]["source"], "openalex")

    def test_web_search_timeout_is_reported_without_fabricated_sources(self):
        agent = ExternalResearchAgent()
        with patch("backend.services.external_research._search_web", side_effect=TimeoutError), patch(
            "backend.services.external_research._fetch_url_text"
        ) as reader:
            context, sources, outcomes = agent.gather_with_report("Search OWASP", plan={
                "use_external": True, "connectors": ["web_search"], "query": "OWASP Input Validation", "max_sources": 2
            })
        reader.assert_not_called()
        self.assertEqual(context, "")
        self.assertEqual(sources, [])
        self.assertEqual(outcomes[0]["status"], "error")
        self.assertIn("TimeoutError", outcomes[0]["error"])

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
