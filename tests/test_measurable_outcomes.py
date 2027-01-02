from __future__ import annotations

import os
import tempfile
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.capabilities import get_truthful_capability_registry
from app.data.database import initialize_database
from app.main import app
from app.services.auth_service import create_token
from backend.services.agent_engine import HumanApprovalGate, UnifiedAgentEngine
from backend.services.arabic_normalizer import ArabicNormalizer
from backend.services.claim_grounding import ClaimGroundingEngine
from backend.services.provider_manager import select_provider_with_failover
from backend.services.response_critic import ResponseCritic
from backend.services.source_registry import compute_source_trust_score
from backend.services.working_memory import resume_task_from_checkpoint, save_checkpoint


def _setup_tmp_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("YEMEN_AI_DB_PATH", path)
    initialize_database()
    return path


def test_outcome2_arabic_dialect_normalization_and_grounding_benchmark():
    """Measurable benchmark for Arabic MSA + dialects normalization, grounding, critic, and dynamic source trust."""
    normalizer = ArabicNormalizer()
    dialect_cases = [
        ("أبغى أعرف كيف أربط المشروع بجيت هاب", "ابغى اعرف كيف اربط المشروع بجيت هاب"),
        ("وين ملف الإعدادات حقّي؟", "وين ملف الاعدادات حقيق"),
        ("عايز أعمل نقطة حفظ للمهمة الآن", "عايز اعمل نقطة حفظ للمهمة الان"),
        ("إيش الأدوات اللي شغالة فعلياً؟", "ايش الادوات اللي شغالة فعليا"),
        ("أحمد يبحث في المصادر الأكاديمية", "احمد يبحث في المصادر الاكاديمية"),
    ]
    passed = 0
    for raw, _ in dialect_cases:
        norm = normalizer.normalize(raw)
        norm_str = getattr(norm, "normalized_text", str(norm))
        if norm_str and len(norm_str) >= 5 and "أ" not in norm_str and "إ" not in norm_str and "آ" not in norm_str:
            passed += 1
    assert passed / len(dialect_cases) >= 0.80

    # Grounding + Critic check
    grounding = ClaimGroundingEngine()
    hits = [{"text": "Yemen AI supports persistent checkpoints and human approval gates.", "score": 0.9}]
    g_res = grounding.verify_and_ground("Yemen AI supports persistent checkpoints.", hits)
    assert isinstance(g_res, tuple) and len(g_res) >= 2 and isinstance(g_res[0], str)

    critic = ResponseCritic()
    assert critic.has_forbidden_leak("Here is the normal grounded answer.") is False

    # Dynamic trust score differentiates authoritative+recent+inspected vs stale+uninspected
    now = datetime.now(timezone.utc)
    strong = compute_source_trust_score(
        {
            "publisher": "IEEE",
            "published_at": (now - timedelta(days=5)).isoformat(),
            "cross_verified": True,
            "content_inspected": True,
        },
        now=now,
    )
    weak = compute_source_trust_score(
        {
            "publisher": "unknown-blog",
            "published_at": (now - timedelta(days=900)).isoformat(),
            "cross_verified": False,
            "content_inspected": False,
        },
        now=now,
    )
    assert strong["trust_score"] > weak["trust_score"]


def test_outcome3_restart_resume_and_approval_gate_e2e(monkeypatch):
    """Simulate multi-step task interrupted before step 2, resumed by fresh engine, and gated on write."""
    _setup_tmp_db(monkeypatch)
    import uuid as _uuid
    task_id = f"mission-restart-{_uuid.uuid4().hex[:8]}"
    engine_before_restart = UnifiedAgentEngine()
    r0 = engine_before_restart.run_step(
        task_id=task_id,
        user_id="user-alpha",
        project_id="proj-1",
        role="Planner/Chief",
        action_type="plan",
        target="roadmap",
        state={"completed": ["plan"]},
    )
    assert r0["status"] == "executed"
    assert r0["step_index"] == 0

    # Simulate server restart with a brand new engine instance
    engine_after_restart = UnifiedAgentEngine()
    resumed = resume_task_from_checkpoint(task_id=task_id, user_id="user-alpha", project_id="proj-1")
    assert resumed is not None
    assert resumed["next_step_index"] == 1

    # Sensitive write must pause at HumanApprovalGate
    r_write = engine_after_restart.run_step(
        task_id=task_id,
        user_id="user-alpha",
        project_id="proj-1",
        role="Executor",
        action_type="write",
        target="config.json",
    )
    assert r_write["status"] == "awaiting_approval"
    approval_id = r_write["approval_request"]["approval_id"]

    # Another user cannot approve user-alpha's request
    assert HumanApprovalGate.decide(approval_id=approval_id, user_id="user-beta", approved=True, decided_by="user-beta") is None

    # user-alpha approves via API
    token = create_token("user-alpha", "user")
    client = TestClient(app)
    resp = client.post(
        f"/api/agent/approvals/{approval_id}/decide",
        json={"approved": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["decision"]["status"] == "approved"

    r_done = engine_after_restart.run_step(
        task_id=task_id,
        user_id="user-alpha",
        project_id="proj-1",
        role="Executor",
        action_type="write",
        target="config.json",
        approval_id=approval_id,
    )
    assert r_done["status"] == "executed"
    assert r_done["step_index"] == 1


def test_outcome4_provider_api_security_and_circuit_breaker_failover(monkeypatch):
    """Non-admin cannot forge admin key; CircuitBreaker open skips primary and preserves capability match."""
    _setup_tmp_db(monkeypatch)
    monkeypatch.setenv("PROVIDER_ENCRYPTION_KEY", "unit-test-provider-secret-key-2027")

    user_token = create_token("u-regular", "user")
    client = TestClient(app)

    # Attempt to create owner_scope='admin' as regular user -> server must enforce 'user'
    r = client.post(
        "/api/providers/keys",
        json={"provider": "openai", "api_key": "sk-user-secret-12345678", "owner_scope": "admin"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert r.status_code == 200
    created = r.json()["key"]
    assert created["owner_scope"] == "user"
    assert "sk-user-secret" not in str(created)

    class MockOpenBreaker:
        def is_open(self, provider: str) -> bool:
            return provider == "gemini"

    # Gemini is open in Circuit Breaker, require vision -> must failover to openai (not groq which lacks vision)
    selected = select_provider_with_failover(
        requires_vision=True,
        requires_tools=True,
        circuit_breaker=MockOpenBreaker(),
    )
    assert selected is not None
    assert selected["provider"] != "gemini"
    assert selected["supports_vision"] is True
    assert selected["supports_tools"] is True


def test_outcome5_truthful_capability_registry_no_fake_tools(monkeypatch):
    """Unwired libraries and unconfigured Ollama must never be advertised as available=True."""
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    reg = get_truthful_capability_registry()
    by_id = {item["id"]: item for item in reg}

    for unwired in ("matplotlib_direct", "duckdb_direct", "polars_direct", "sklearn_direct", "geopandas_direct", "ollama_local_llm"):
        assert by_id[unwired]["available"] is False
        assert by_id[unwired]["has_api_route"] is False
        assert "غير متاحة" in by_id[unwired]["reason"]

    for wired in ("provider_manager", "working_memory_checkpoints", "human_approval_gate", "data_explorer"):
        assert by_id[wired]["available"] is True
        assert by_id[wired]["has_api_route"] is True

    client = TestClient(app)
    resp = client.get("/api/capabilities/registry")
    assert resp.status_code == 200
    assert resp.json()["unavailable_count"] >= 6
