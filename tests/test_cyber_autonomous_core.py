from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token
from app.services.cyber_agents import list_cyber_agents, route_cyber_agent
from app.services.cyber_autonomous_core import (
    cancel_mission,
    classify_and_route_task,
    create_mission,
    list_memory,
    list_skills,
    record_memory,
    record_skill_evaluation,
)


def _cookies(sub: str) -> dict[str, str]:
    return {"yemen_ai_token": create_token(sub, "admin")}


def test_eight_specialist_agents_registered_and_routable():
    agents = list_cyber_agents()
    assert len(agents) == 8
    assert route_cyber_agent("Review Dockerfile root user and IAM policy").agent_id == "cloud_security"
    assert route_cyber_agent("Inspect TLS and firewall port rules on network").agent_id == "network_security"
    assert route_cyber_agent("Build containment and recovery playbook for breach").agent_id == "incident_response"


def test_state_router_classifies_mastered_unknown_and_complex_tasks():
    mastered = classify_and_route_task("Check HTTP CSP headers", actor_id="auto_test_u1")
    assert mastered["state"] == "STATE_A_MASTERED"
    assert mastered["delegation_needed"] is False

    unknown = classify_and_route_task("Quantum post-cryptography lattice verification", actor_id="auto_test_u1")
    assert unknown["state"] == "STATE_C_UNKNOWN"
    assert unknown["operating_mode"] == "autonomous_learning"

    complex_task = classify_and_route_task("Scan python code with SAST and check CVE-2024-3094 and forensics timeline", actor_id="auto_test_u1")
    assert complex_task["state"] == "STATE_D_COMPLEX"
    assert complex_task["operating_mode"] == "autonomous_mission"


def test_skill_evaluation_demotes_on_failure_and_promotes_on_passes():
    skills = list_skills()
    assert any(s["skill_id"] == "python_ast_sast" for s in skills)

    degraded = record_skill_evaluation("dependency_manifest_audit", passed=False, evidence_ref="test-fail", actor_id="auto_test_u1")
    assert degraded["status"] == "DEGRADED"

    # Recover with 3+ passing evaluations
    for i in range(4):
        recovered = record_skill_evaluation("dependency_manifest_audit", passed=True, evidence_ref=f"test-pass-{i}", actor_id="auto_test_u1")
    assert recovered["status"] in {"VALIDATED", "MASTERED"}


def test_memory_and_missions_are_tenant_isolated():
    record_memory(
        actor_id="tenant_alice",
        layer="knowledge",
        title="Alice private finding",
        content="Secret-free observation",
    )
    assert any(m["title"] == "Alice private finding" for m in list_memory("tenant_alice"))
    assert all(m["title"] != "Alice private finding" for m in list_memory("tenant_bob"))

    msn = create_mission(actor_id="tenant_alice", title="Audit API", objective="Check HTTP CSP headers")
    assert msn["status"] == "COMPLETED"
    assert cancel_mission("tenant_bob", msn["mission_id"]) is None
    cancelled = cancel_mission("tenant_alice", msn["mission_id"])
    assert cancelled is not None and cancelled["status"] == "CANCELLED"


def test_autonomous_api_endpoints_end_to_end():
    with TestClient(app) as client:
        client.cookies.update(_cookies("auto_api_alice"))

        skills = client.get("/api/cyber/autonomous/skills")
        assert skills.status_code == 200
        assert len(skills.json()["skills"]) >= 10

        routed = client.post("/api/cyber/autonomous/route", json={"query": "Inspect JWT token alg=none"})
        assert routed.status_code == 200
        assert routed.json()["state"] == "STATE_A_MASTERED"

        mem = client.post(
            "/api/cyber/autonomous/memory",
            json={"layer": "strategy", "title": "JWT check first", "content": "Always verify alg and exp."},
        )
        assert mem.status_code == 200

        msn = client.post(
            "/api/cyber/missions",
            json={"title": "SOC Triage Mission", "objective": "Analyze SSH log brute force"},
        )
        assert msn.status_code == 200
        mid = msn.json()["mission"]["mission_id"]

        metrics = client.get("/api/cyber/metrics")
        assert metrics.status_code == 200
        assert metrics.json()["skills"]["total"] >= 10

        # Bob cannot cancel Alice's mission
        client.cookies.update(_cookies("auto_api_bob"))
        assert client.post(f"/api/cyber/missions/{mid}/cancel").status_code == 404
