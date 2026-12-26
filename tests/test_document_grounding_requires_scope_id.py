from backend.services.claim_grounding import ClaimGroundingEngine


def test_strict_document_mode_abstains_without_an_explicit_document_id():
    engine = ClaimGroundingEngine()
    answer, claims, stats = engine.verify_and_ground(
        "The document supports this claim with evidence.",
        [{"id": "unscoped", "text": "The document supports this claim with evidence.", "metadata": {"document_id": "doc-a"}}],
        is_document_active=True,
        active_document_id=None,
    )

    assert answer == engine.ABSTAIN_DOCUMENT_MSG
    assert claims[0].status == "unsupported"
    assert claims[0].evidence_ids == []
    assert stats["abstained"] is True
    assert stats["reason"] == "missing_active_document_id"
