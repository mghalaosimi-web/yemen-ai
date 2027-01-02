from __future__ import annotations

import os
import tempfile

from app.data.database import initialize_database
from backend.services.agent_engine import AGENT_ROLES, HumanApprovalGate, UnifiedAgentEngine
from backend.services.provider_manager import (
    decrypt_api_key,
    delete_provider_key,
    encrypt_api_key,
    list_capabilities,
    list_provider_keys,
    mask_api_key,
    save_provider_key,
    select_provider_with_failover,
    test_provider_key as verify_provider_key,
)
from backend.services.working_memory import (
    load_latest_checkpoint,
    resume_task_from_checkpoint,
    save_checkpoint,
)


def _setup_tmp_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("YEMEN_AI_DB_PATH", path)
    initialize_database()
    return path


def test_phase2_encryption_and_user_isolation(monkeypatch):
    _setup_tmp_db(monkeypatch)
    monkeypatch.setenv("PROVIDER_ENCRYPTION_KEY", "test-provider-key-32-bytes-minimum")

    raw_secret = "sk-super-secret-value-987654"
    enc = encrypt_api_key(raw_secret)
    assert raw_secret not in enc
    assert decrypt_api_key(enc) == raw_secret
    assert mask_api_key(raw_secret) == "sk-s...7654"

    k1 = save_provider_key(provider="openai", api_key=raw_secret, owner_scope="user", user_id="u1")
    assert k1["masked_key"] == "sk-s...7654"

    # u2 cannot see, test, or delete u1's key
    assert list_provider_keys(user_id="u2", is_admin=False) == []
    assert verify_provider_key(key_id=k1["id"], user_id="u2", is_admin=False) is None
    assert delete_provider_key(key_id=k1["id"], user_id="u2", is_admin=False) is False

    # u1 can see and test their own key
    u1_keys = list_provider_keys(user_id="u1", is_admin=False)
    assert any(k["id"] == k1["id"] for k in u1_keys)
    assert "encrypted_key" not in u1_keys[0]
    res = verify_provider_key(key_id=k1["id"], user_id="u1", is_admin=False)
    assert res["last_test_status"] == "valid_format"


def test_phase2_capability_failover_and_ollama_disabled(monkeypatch):
    _setup_tmp_db(monkeypatch)
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)

    caps = list_capabilities()
    ollama_caps = [c for c in caps if c["provider"] == "ollama"]
    assert all(not c["enabled"] for c in ollama_caps)

    # Require audio + 500k context -> must not pick groq or gpt-4o-mini
    selected = select_provider_with_failover(requires_audio=True, min_context=500_000)
    assert selected is not None
    assert selected["provider"] == "gemini"
    assert selected["supports_audio"] is True

    # Impossible requirement -> returns None instead of mismatching model
    impossible = select_provider_with_failover(min_context=50_000_000)
    assert impossible is None


def test_phase3_working_memory_isolation_and_resume(monkeypatch):
    _setup_tmp_db(monkeypatch)
    save_checkpoint(
        task_id="task-100",
        user_id="u1",
        project_id="proj-a",
        step_index=0,
        status="running",
        state={"step": "init"},
    )
    save_checkpoint(
        task_id="task-100",
        user_id="u1",
        project_id="proj-a",
        step_index=1,
        status="running",
        state={"step": "fetched"},
    )

    # Isolated from u2 and from proj-b
    assert load_latest_checkpoint(task_id="task-100", user_id="u2", project_id="proj-a") is None
    assert load_latest_checkpoint(task_id="task-100", user_id="u1", project_id="proj-b") is None

    resumed = resume_task_from_checkpoint(task_id="task-100", user_id="u1", project_id="proj-a")
    assert resumed is not None
    assert resumed["last_completed_step"] == 1
    assert resumed["next_step_index"] == 2
    assert resumed["state"]["step"] == "fetched"


def test_phase4_unified_agent_and_human_approval_gate(monkeypatch):
    _setup_tmp_db(monkeypatch)
    assert AGENT_ROLES == ("Planner/Chief", "Executor", "Researcher", "Reviewer")
    engine = UnifiedAgentEngine()

    # Non-sensitive read executes immediately
    r_read = engine.run_step(
        task_id="t-agent-1",
        user_id="u1",
        role="Researcher",
        action_type="read",
        target="docs/readme.md",
    )
    assert r_read["status"] == "executed"

    # Sensitive write is blocked until approved
    r_write = engine.run_step(
        task_id="t-agent-1",
        user_id="u1",
        role="Executor",
        action_type="write",
        target="app/main.py",
    )
    assert r_write["status"] == "awaiting_approval"
    approval_id = r_write["approval_request"]["approval_id"]

    # Approve and retry
    decided = HumanApprovalGate.decide(
        approval_id=approval_id,
        user_id="u1",
        approved=True,
        decided_by="u1",
    )
    assert decided["status"] == "approved"

    r_write_ok = engine.run_step(
        task_id="t-agent-1",
        user_id="u1",
        role="Executor",
        action_type="write",
        target="app/main.py",
        approval_id=approval_id,
    )
    assert r_write_ok["status"] == "executed"


def test_injected_context_does_not_trigger_external_research():
    from backend.services.conversation_orchestrator import _needs_external_research, _should_run_external_research

    injected = (
        "[سياق GitHub المباشر للحساب المصرّح به]\n"
        "https://github.com/mghalaosimi-web/yemen-ai\n\n"
        "[سؤال المستخدم]\n"
        "قيّم نفسك عملياً في 4 نقاط: ما الآلية التي تمنعك من حذف ملف مهم في مشروع؟"
    )
    assert _needs_external_research(injected) is False
    assert _should_run_external_research("agent", injected) is False

