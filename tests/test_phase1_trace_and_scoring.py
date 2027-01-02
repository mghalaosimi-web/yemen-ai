from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.data import database
from backend.services.source_registry import compute_source_trust_score


def test_execution_trace_persists_in_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "trace_test.db")
    database.initialize_database()

    database.record_execution_trace(
        trace_id="tr_test_001",
        session_id="user1:sess1",
        ai_mode="deep",
        route_selected="ai_mode_deep",
        provider="gemini",
        model="gemini-3.5-flash-lite",
        latency_ms=42.5,
        claim_grounding_used=True,
        response_critic_used=True,
        fallback_used=False,
        error_summary="",
    )
    rows = database.list_execution_traces(limit=10)
    assert len(rows) == 1
    row = rows[0]
    assert row["trace_id"] == "tr_test_001"
    assert row["session_id"] == "user1:sess1"
    assert row["ai_mode"] == "deep"
    assert row["provider"] == "gemini"
    assert row["claim_grounding_used"] == 1
    assert row["response_critic_used"] == 1
    assert row["fallback_used"] == 0


def test_source_trust_score_changes_dynamically():
    now = datetime(2027, 1, 2, tzinfo=timezone.utc)
    recent_official = compute_source_trust_score(
        {
            "source_type": "official_docs",
            "publisher": "OWASP",
            "updated_at": (now - timedelta(days=5)).isoformat(),
            "verification_status": "verified",
            "cross_verified_count": 2,
            "content_inspected": True,
        },
        now=now,
    )
    stale_unverified_web = compute_source_trust_score(
        {
            "source_type": "web",
            "publisher": "unknown-blog",
            "updated_at": (now - timedelta(days=1500)).isoformat(),
            "verification_status": "unverified",
            "cross_verified_count": 0,
            "content_inspected": False,
        },
        now=now,
    )
    assert recent_official["trust_score"] > stale_unverified_web["trust_score"]
    assert 0.0 < stale_unverified_web["trust_score"] < 0.4
    assert recent_official["trust_score"] > 0.85
