import pytest

from backend.services.conversation_orchestrator import _should_abstain_for_external_evidence


@pytest.mark.parametrize(
    ("research_requested", "should_abstain", "requires_retrieval", "has_hits", "document_active", "expected"),
    [
        (False, True, True, False, False, False),  # ordinary chat must use the model answer
        (False, True, False, False, False, False),  # greetings and simple conversation
        (True, True, True, False, False, True),  # explicit research with no usable evidence
        (True, True, True, True, False, False),  # evidence exists
        (True, True, True, False, True, False),  # document scope is handled separately
        (True, False, True, False, False, False),  # confidence policy does not require abstention
    ],
)
def test_abstention_is_limited_to_explicit_external_research(
    research_requested, should_abstain, requires_retrieval,
    has_hits, document_active, expected,
):
    assert _should_abstain_for_external_evidence(
        research_was_requested=research_requested,
        should_abstain=should_abstain,
        requires_retrieval=requires_retrieval,
        has_grounding_hits=has_hits,
        document_active=document_active,
    ) is expected
