"""Regression tests for keeping generated conversation text out of curated graph knowledge."""

from backend.services.intelligence_service import IntelligenceService


def test_chat_does_not_promote_generated_answer_to_knowledge_graph(monkeypatch):
    service = IntelligenceService()

    def forbidden_ingest(*args, **kwargs):
        raise AssertionError("chat turns must not be ingested as curated graph knowledge")

    monkeypatch.setattr(service.graph, "ingest_text", forbidden_ingest)
    result = service.chat("مرحبا", session_id="graph-ingestion-policy-test")

    assert result["status"] in {"ok", "degraded"}
    policy = result["reasoning"]["knowledge_graph_ingestion"]
    assert policy["performed"] is False
    assert policy["reason"] == "conversation_content_is_not_curated_knowledge"
    assert policy["conversation_memory_stored"] is True


def test_curated_graph_ingestion_remains_available():
    service = IntelligenceService()
    result = service.graph.ingest_text(
        "Yemen AI منصة معرفة واختبار هندسة برمجيات",
        source_ref="explicit-curated-test",
    )
    assert result["nodes"] >= 1
