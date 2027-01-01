from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token
from app.services.cyber_agents import list_cyber_agents, route_cyber_agent
from app.services.cyber_forensics import analyze_forensic_artifact
from app.services.cyber_threat_intel import search_threat_intel
from app.services.cyber_tools import analyze_python_sast_snippet, audit_requirements_manifest
from cyber_executor.cases.log_detection.analyze_web import ACCESS_LOG_PATH, analyze_web_access_log


def _owner_cookies(sub: str = "cyber_ext_owner") -> dict[str, str]:
    return {"yemen_ai_token": create_token(sub, "admin")}


def test_threat_intel_finds_cisa_kev_mitre_and_owasp():
    res = search_threat_intel("CVE-2024-3094 T1190 A03")
    assert any(item["cve_id"] == "CVE-2024-3094" for item in res["cisa_kev"])
    assert any(item["id"] == "T1190" for item in res["mitre_attack"])
    assert any(item["id"] == "A03:2021" for item in res["owasp_top10"])


def test_forensics_extracts_hashes_iocs_and_timeline():
    sample = (
        "2026-12-31T10:15:00Z ALERT src=203.0.113.45 url=https://evil.example.com/drop "
        "cve=CVE-2024-3094 email=attacker@evil.example.com"
    )
    report = analyze_forensic_artifact(sample, filename="triage.log", case_label="CASE-99", actor_id="alice")
    assert report["case_label"] == "CASE-99"
    assert len(report["hashes"]["sha256"]) == 64
    assert len(report["hashes"]["sha512"]) == 128
    assert "203.0.113.45" in report["iocs"]["ipv4"]
    assert "CVE-2024-3094" in report["iocs"]["cves"]
    assert len(report["timeline"]) == 1
    assert report["chain_of_custody"][0]["actor"] == "alice"


def test_specialist_agents_route_deterministically():
    assert len(list_cyber_agents()) == 8
    assert route_cyber_agent("Please inspect CVE-2024-3094 and MITRE T1190").agent_id == "threat_intel"
    assert route_cyber_agent("Scan this Python eval() code with SAST").agent_id == "appsec_sast"
    assert route_cyber_agent("Extract sha256 IOCs and chain of custody").agent_id == "forensics_ir"
    assert route_cyber_agent("Analyze ssh brute force log alert").agent_id == "soc_analyst"


def test_sast_snippet_and_dependency_audit():
    code = (
        "import subprocess, tempfile\n"
        "API_TOKEN = 'hardcoded-demo'\n"
        "cursor.execute(f'SELECT * FROM users WHERE id={uid}')\n"
        "tempfile.mktemp()\n"
        "subprocess.run('id', shell=True)\n"
    )
    sast = analyze_python_sast_snippet(code, filename="demo.py")
    rule_ids = {f["rule_id"] for f in sast["findings"]}
    assert {"PYSEC002", "PYSEC007", "PYSEC008", "PYSEC009"} <= rule_ids

    deps = audit_requirements_manifest("fastapi>=0.115\npycrypto==2.6.1\nrequests==2.32.3\n")
    assert deps["total_packages"] == 3
    assert deps["pinned_count"] == 2
    assert deps["unpinned_count"] == 1
    assert any(f["package"] == "pycrypto" for f in deps["findings"])


def test_web_access_log_triage_detects_recon_sqli_lfi():
    result = analyze_web_access_log(ACCESS_LOG_PATH.read_text(encoding="utf-8"))
    assert result["total_parsed_events"] == 6
    assert result["rule_hits"]["WEB-RECON-001"] >= 1
    assert result["rule_hits"]["WEB-SQLI-002"] >= 1
    assert result["rule_hits"]["WEB-LFI-003"] >= 1
    assert len(result["incident_candidates"]) >= 2


def test_cyber_extended_api_endpoints_and_incident_isolation():
    with TestClient(app) as client:
        client.cookies.update(_owner_cookies("cyber_ext_alice"))

        agents = client.get("/api/cyber/agents")
        assert agents.status_code == 200
        assert len(agents.json()["agents"]) == 8

        sast = client.post("/api/cyber/tools/sast", json={"source": "eval('1+1')", "filename": "x.py"})
        assert sast.status_code == 200
        assert sast.json()["findings"][0]["rule_id"] == "PYSEC001"

        deps = client.post("/api/cyber/tools/dependencies", json={"requirements_text": "requests>=2.0\n"})
        assert deps.status_code == 200
        assert deps.json()["unpinned_count"] == 1

        forensics = client.post(
            "/api/cyber/tools/forensics",
            json={"content": "2026-12-31T00:00:00Z ip=198.51.100.10", "filename": "ev.log", "case_label": "INC-1"},
        )
        assert forensics.status_code == 200
        assert "198.51.100.10" in forensics.json()["iocs"]["ipv4"]

        intel = client.get("/api/cyber/threat-intel/lookup", params={"q": "T1190"})
        assert intel.status_code == 200
        assert intel.json()["mitre_attack"][0]["id"] == "T1190"

        created = client.post(
            "/api/cyber/incidents",
            json={"title": "SSH Brute Force Burst", "severity": "high", "source_ip": "203.0.113.45"},
        )
        assert created.status_code == 200
        inc_id = created.json()["incident"]["incident_id"]

        patched = client.patch(
            f"/api/cyber/incidents/{inc_id}",
            json={"status": "contained", "analyst_notes": "Blocked source IP in lab firewall."},
        )
        assert patched.status_code == 200
        assert patched.json()["incident"]["status"] == "contained"

        listed = client.get("/api/cyber/incidents")
        assert listed.status_code == 200
        assert any(i["incident_id"] == inc_id for i in listed.json()["incidents"])

        # Another account must not see or modify alice's incident
        client.cookies.update(_owner_cookies("cyber_ext_bob"))
        bob_list = client.get("/api/cyber/incidents")
        assert bob_list.status_code == 200
        assert all(i["incident_id"] != inc_id for i in bob_list.json()["incidents"])
        assert client.patch(f"/api/cyber/incidents/{inc_id}", json={"status": "resolved"}).status_code == 404

        iac = client.post(
            "/api/cyber/tools/iac",
            json={"filename": "Dockerfile", "content": "FROM python:latest\nUSER root\n"},
        )
        assert iac.status_code == 200
        iac_rules = {f["rule_id"] for f in iac.json()["findings"]}
        assert {"IAC001", "IAC002"} <= iac_rules

        ws = client.get("/api/cyber/execution/worker-status")
        assert ws.status_code == 200
        assert "configured" in ws.json() and "reachable" in ws.json()
