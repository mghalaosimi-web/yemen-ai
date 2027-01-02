from __future__ import annotations

import os
import tempfile
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.data.database import connect, initialize_database
from app.main import app
from app.services.auth_service import create_token
from backend.services.agent_engine import AutonomousMissionLoop, HumanApprovalGate
from backend.services.backup_service import export_state_backup, get_storage_health, restore_state_backup
from backend.services.memory_consolidation import consolidate_memories
from backend.services.research_missions import run_research_mission
from backend.services.skill_forge import create_skill_draft, rollback_skill, verify_and_activate_skill


def _setup_tmp_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("YEMEN_AI_DB_PATH", path)
    monkeypatch.setattr("app.data.database.DB_PATH", path)
    initialize_database()
    return path


def test_p0_backup_and_restore_roundtrip(monkeypatch):
    _setup_tmp_db(monkeypatch)
    # Create a skill & checkpoint, export backup, wipe tables, restore backup
    sk = create_skill_draft(
        user_id="u-backup",
        name="daily-audit",
        description="audit",
        steps=[{"action": "scan"}],
        test_assertions=[{"expect": "ok"}],
    )
    health = get_storage_health()
    assert health["table_counts"]["skill_forge_skills"] >= 1

    snap = export_state_backup()
    assert snap["checksum_sha256"]

    with connect() as conn:
        conn.execute("DELETE FROM skill_forge_skills WHERE skill_id=?", (sk["skill_id"],))
        conn.commit()
    assert get_storage_health()["table_counts"]["skill_forge_skills"] == 0

    res = restore_state_backup(snap)
    assert res["restored"] is True
    assert get_storage_health()["table_counts"]["skill_forge_skills"] >= 1

    # Non-admin cannot access /api/agent/storage/backup
    user_token = create_token("u-backup", "user")
    admin_token = create_token("admin-1", "admin")
    client = TestClient(app)
    assert client.get("/api/agent/storage/backup", headers={"Authorization": f"Bearer {user_token}"}).status_code == 403
    assert client.get("/api/agent/storage/backup", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200


def test_p1_autonomous_mission_loop_pause_and_resume(monkeypatch):
    _setup_tmp_db(monkeypatch)
    task_id = f"auto-{uuid.uuid4().hex[:8]}"
    steps = [
        {"role": "Planner/Chief", "action_type": "plan", "target": "architecture"},
        {"role": "Researcher", "action_type": "read", "target": "docs"},
        {"role": "Executor", "action_type": "write", "target": "app/new_module.py"},
        {"role": "Reviewer", "action_type": "verify", "target": "tests"},
    ]
    loop = AutonomousMissionLoop()
    r1 = loop.run_mission(task_id=task_id, user_id="u-mission", goal="Build module", steps=steps)
    assert r1["status"] == "awaiting_approval"
    assert r1["paused_at_step"] == 2
    assert len(r1["executed_steps"]) == 2

    approval_id = r1["approval_request"]["approval_id"]
    HumanApprovalGate.decide(approval_id=approval_id, user_id="u-mission", approved=True, decided_by="u-mission")

    # Resume with fresh loop instance
    r2 = AutonomousMissionLoop().run_mission(
        task_id=task_id,
        user_id="u-mission",
        goal="Build module",
        steps=steps,
        approval_id=approval_id,
    )
    assert r2["status"] == "completed"
    assert len(r2["executed_steps"]) == 2  # Only steps 2 and 3 ran after resume!


def test_p1_memory_consolidation_and_research_mission(monkeypatch):
    _setup_tmp_db(monkeypatch)
    with connect() as conn:
        conn.execute(
            "INSERT INTO memories (session_id, memory_type, content, importance) VALUES (?, ?, ?, ?)",
            ("u-cons:s1", "context", "User prefers FastAPI", 0.8),
        )
        conn.execute(
            "INSERT INTO memories (session_id, memory_type, content, importance) VALUES (?, ?, ?, ?)",
            ("u-cons:s1", "context", "User prefers FastAPI", 0.8),
        )
        conn.execute(
            "INSERT INTO memories (session_id, memory_type, content, importance) VALUES (?, ?, ?, ?)",
            ("u-other:s1", "context", "User prefers FastAPI", 0.8),
        )
        conn.commit()

    res = consolidate_memories(user_id="u-cons")
    assert res["removed_duplicates"] == 1

    now = datetime.now(timezone.utc)
    report = run_research_mission(
        topic="Edge AI",
        sources=[
            {
                "title": "IEEE Edge Paper",
                "publisher": "IEEE",
                "published_at": (now - timedelta(days=10)).isoformat(),
                "cross_verified": True,
                "content_inspected": True,
                "claim_topic": "latency",
                "stance": "supports",
            },
            {
                "title": "Blog Post",
                "publisher": "unknown-blog",
                "published_at": (now - timedelta(days=400)).isoformat(),
                "cross_verified": False,
                "content_inspected": False,
                "claim_topic": "latency",
                "stance": "refutes",
            },
        ],
        now=now,
    )
    assert report["status"] == "completed"
    assert len(report["contradictions"]) == 1
    assert len(report["uncertainties"]) == 1
    assert report["sources"][0]["title"] == "IEEE Edge Paper"


def test_p2_skill_forge_verify_promote_and_rollback(monkeypatch):
    _setup_tmp_db(monkeypatch)
    draft = create_skill_draft(
        user_id="u-sk",
        name="repo-health-check",
        description="Checks repo",
        steps=[{"action": "check_ci"}],
        test_assertions=[{"expect": "green"}],
    )
    assert draft["status"] == "draft"

    promoted = verify_and_activate_skill(skill_id=draft["skill_id"], user_id="u-sk")
    assert promoted is not None
    assert promoted["status"] == "active"
    assert promoted["version"] == 2
    assert promoted["test_passed"] is True

    rolled = rollback_skill(skill_id=draft["skill_id"], user_id="u-sk")
    assert rolled is not None
    assert rolled["rolled_back_to_version"] == 1
    assert rolled["status"] == "draft"


def test_plugins_hub_100_categorized_with_icons(monkeypatch):
    _setup_tmp_db(monkeypatch)
    from app.services.projects_plugins import get_plugins_hub

    hub = get_plugins_hub("u-plug-test")
    assert len(hub) >= 100
    cats = {p.get("category") for p in hub}
    for expected_cat in ("programming", "design", "ai", "storage", "deploy", "security", "productivity", "analytics"):
        assert expected_cat in cats
    ext = [p for p in hub if p.get("kind") == "oauth_or_token"]
    assert len(ext) >= 95
    assert all(p.get("icon_url", "").startswith("https://cdn.simpleicons.org/") for p in hub)
    assert all(p.get("connected") is False for p in ext)


def test_sop_engine_list_run_and_approval_gate(monkeypatch):
    _setup_tmp_db(monkeypatch)
    from backend.services.sop_engine import list_sops, run_sop

    sops = list_sops()
    assert len(sops) >= 4
    assert any(s["sop_id"] == "sop_incident_triage" for s in sops)

    # Non-sensitive SOP completes immediately
    res_backup = run_sop(sop_id="sop_backup_verify", user_id="u-sop")
    assert res_backup["status"] == "completed"

    # Sensitive SOP pauses at HumanApprovalGate, then resumes to completion
    res_soc = run_sop(sop_id="sop_incident_triage", user_id="u-sop", task_id="soc-sop-1")
    assert res_soc["status"] == "awaiting_approval"
    aid = res_soc["approval_request"]["approval_id"]
    HumanApprovalGate.decide(approval_id=aid, user_id="u-sop", approved=True, decided_by="u-sop")

    res_soc_done = run_sop(sop_id="sop_incident_triage", user_id="u-sop", task_id="soc-sop-1", approval_id=aid)
    assert res_soc_done["status"] == "completed"


