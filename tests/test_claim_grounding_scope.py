from backend.services.claim_grounding import ClaimGroundingEngine


def test_strict_document_mode_ignores_evidence_from_other_documents():
    engine = ClaimGroundingEngine()
    claim = "The platform supports encrypted offline maps for every district."
    hits = [
        {
            "id": "target-chunk",
            "text": "The document describes administrator preferences and the application layout.",
            "metadata": {"document_id": "doc-a", "source": "target-document"},
        },
        {
            "id": "foreign-chunk",
            "text": claim,
            "metadata": {"document_id": "doc-b", "source": "another-document"},
        },
    ]

    answer, claims, stats = engine.verify_and_ground(
        claim, hits, is_document_active=True, active_document_id="doc-a"
    )

    assert answer == engine.ABSTAIN_DOCUMENT_MSG
    assert claims[0].status == "unsupported"
    assert claims[0].evidence_ids == []
    assert stats["abstained"] is True


def test_strict_document_mode_abstains_when_only_foreign_document_hits_exist():
    engine = ClaimGroundingEngine()
    answer, claims, stats = engine.verify_and_ground(
        "The platform supports encrypted offline maps for every district.",
        [{"id": "foreign", "text": "The platform supports encrypted offline maps for every district.", "metadata": {"document_id": "doc-b"}}],
        is_document_active=True,
        active_document_id="doc-a",
    )

    assert answer == engine.ABSTAIN_DOCUMENT_MSG
    assert stats["abstained"] is True
    assert claims[0].status == "unsupported"
