"""Tests for all 6 Yemen AI capability upgrades."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_six_capabilities_end_to_end(tmp_path, monkeypatch):
    import app.services.deep_research as dr_mod
    import app.services.unified_memory as mem_mod

    monkeypatch.setattr(mem_mod, "_MEM_PATH", tmp_path / "unified_mem.json")

    async def _fake_wiki(_q: str):
        return [{"source": "Wikipedia", "title": "Cybersecurity", "summary": "Info", "url": "https://en.wikipedia.org/wiki/Computer_security", "reliability": "community_encyclopedia"}]

    async def _fake_empty(_q: str):
        return []

    monkeypatch.setattr(dr_mod, "_fetch_wikipedia", _fake_wiki)
    monkeypatch.setattr(dr_mod, "_fetch_arxiv", _fake_empty)
    monkeypatch.setattr(dr_mod, "_fetch_github_projects", _fake_empty)

    client = TestClient(app)

    # 1. Live Deep Research
    r_dr = client.post("/api/capabilities/deep-research", json={"query": "SQL injection", "include_security": True})
    assert r_dr.status_code == 200
    assert r_dr.json()["sources_count"] >= 1

    # 2. Unified Memory Snapshot
    r_mem_save = client.post(
        "/api/capabilities/memory-snapshot",
        json={"preferences": {"lang": "ar", "theme": "dark"}, "notes": ["Test note"]},
    )
    assert r_mem_save.status_code == 200
    assert r_mem_save.json()["schema"] == "yemen-ai.unified-memory.v1"
    assert "Test note" in r_mem_save.json()["notes"]

    # 3. Sigma & YARA Detection Rule Lab
    sigma_rule = (
        "title: Suspicious SQLi Probe\n"
        "logsource:\n  category: webserver\n"
        "detection:\n  selection:\n    cs-uri-query|contains: 'UNION SELECT'\n  condition: selection\n"
        "level: high\n"
    )
    r_sig = client.post(
        "/api/capabilities/detection-rule",
        json={"rule_type": "sigma", "rule_text": sigma_rule, "sample_text": 'GET /search?q=1 UNION SELECT 1,2 HTTP/1.1'},
    )
    assert r_sig.status_code == 200
    assert r_sig.json()["valid"] is True
    assert r_sig.json()["matched"] is True

    yara_rule = 'rule SuspiciousShell { strings: $a = "subprocess.run" condition: $a }'
    r_yara = client.post(
        "/api/capabilities/detection-rule",
        json={"rule_type": "yara", "rule_text": yara_rule, "sample_text": "subprocess.run('id', shell=True)"},
    )
    assert r_yara.status_code == 200
    assert r_yara.json()["valid"] is True
    assert r_yara.json()["matched"] is True

    # 4. Animation Storyboard & Lottie JSON Export
    r_sb = client.post("/api/animation/storyboard", json={"prompt": "رحلة صاروخ", "scenes_count": 3, "style": "vibrant"})
    assert r_sb.status_code == 200
    sb = r_sb.json()["storyboard"]
    assert sb["scenes_count"] == 3

    r_lot = client.post("/api/animation/export/lottie", json={"scene": sb["scenes"][0]})
    assert r_lot.status_code == 200
    assert r_lot.json()["lottie"]["v"] == "5.7.4"
    assert len(r_lot.json()["lottie"]["layers"]) >= 3

    # 5. Safe Code Sandbox (allows safe math, blocks subprocess/os)
    r_ok_code = client.post("/api/capabilities/run-code", json={"code": "print(2 + 3 * 4)"})
    assert r_ok_code.status_code == 200
    assert r_ok_code.json()["ok"] is True
    assert "14" in r_ok_code.json()["stdout"]

    r_bad_code = client.post("/api/capabilities/run-code", json={"code": "import os\nprint(os.listdir('.'))"})
    assert r_bad_code.status_code == 200
    assert r_bad_code.json()["blocked"] is True

    # 6. Data Explorer + SVG Chart
    r_data = client.post("/api/capabilities/analyze-data", json={"raw_text": "name,score\nAli,95\nSara,88", "title": "Scores"})
    assert r_data.status_code == 200
    assert r_data.json()["rows_count"] == 2
    assert r_data.json()["numeric_stats"]["score"]["max"] == 95.0
    assert "<svg" in r_data.json()["svg_chart"]

    # 7. Instant Web App Builder, Visual Asset, Doc Extractor, Watchers & Catalog
    r_app = client.post("/api/capabilities/build-app", json={"prompt": "منصة تعليمية يمنية", "template": "landing"})
    assert r_app.status_code == 200
    assert "<!DOCTYPE html>" in r_app.json()["html_code"]

    r_vis = client.post("/api/capabilities/visual-asset", json={"title": "Yemen AI Flow"})
    assert r_vis.status_code == 200
    assert "<svg" in r_vis.json()["svg_markup"]

    r_doc = client.post("/api/capabilities/extract-doc", json={"content": "<h1>Hello</h1> Visit https://yemen-ai-platform.onrender.com or m.gh.alaosimi@gmail.com"})
    assert r_doc.status_code == 200
    assert r_doc.json()["word_count"] >= 4
    assert "https://yemen-ai-platform.onrender.com" in r_doc.json()["urls"]

    r_cat = client.get("/api/capabilities/catalog")
    assert r_cat.status_code == 200
    assert len(r_cat.json()["capabilities"]) >= 12

    # 8. Plugins & Connectors Hub (Google Drive, GitHub, Vercel, Render, Cloudflare, Supabase)
    r_pl = client.get("/api/capabilities/plugins")
    assert r_pl.status_code == 200
    plugin_ids = {p["id"] for p in r_pl.json()["plugins"]}
    assert {"google_drive", "github", "vercel", "render", "cloudflare", "supabase"}.issubset(plugin_ids)

    r_conn = client.post(
        "/api/capabilities/plugins/connect",
        json={"plugin_id": "vercel", "project_name": "yemen-ai-ui", "endpoint": "https://yemen-ai.vercel.app", "token": "vercel_secret_123456"},
    )
    assert r_conn.status_code == 200
    assert r_conn.json()["plugin"]["connected"] is True
    assert r_conn.json()["plugin"]["token_masked"] == "ver...456"

    r_disc = client.post("/api/capabilities/plugins/disconnect", json={"plugin_id": "vercel"})
    assert r_disc.status_code == 200

    # 9. Projects & Isolated Project Chats
    r_proj = client.post(
        "/api/capabilities/projects",
        json={"name": "مشروع الأمن السيبراني", "system_prompt": "أجب باختصار", "linked_repo": "mghalaosimi-web/yemen-ai"},
    )
    assert r_proj.status_code == 200
    pid = r_proj.json()["project"]["id"]

    r_pchat = client.post(
        f"/api/capabilities/projects/{pid}/chats",
        json={"title": "فحص الثغرات", "messages": [{"role": "user", "content": "افحص المشروع"}]},
    )
    assert r_pchat.status_code == 200
    cid = r_pchat.json()["chat"]["id"]

    r_plist = client.get(f"/api/capabilities/projects/{pid}/chats")
    assert r_plist.status_code == 200
    assert len(r_plist.json()["chats"]) == 1
    assert r_plist.json()["chats"][0]["id"] == cid

    r_pdel = client.delete(f"/api/capabilities/projects/{pid}")
    assert r_pdel.status_code == 200

    # 10. Live Open-Source Tools Runner
    r_tcat = client.get("/api/capabilities/tools/catalog")
    assert r_tcat.status_code == 200
    assert len(r_tcat.json()["tools"]) >= 7

    r_sast = client.post(
        "/api/capabilities/tools/run",
        json={"tool_id": "code_sast_scan", "content": "api_key = 'sk-test-1234567890'\neval(user_input)", "authorized": True},
    )
    assert r_sast.status_code == 200
    assert r_sast.json()["status"] == "completed"
    assert len(r_sast.json()["findings"]) >= 2

    r_ioc = client.post(
        "/api/capabilities/tools/run",
        json={"tool_id": "hash_ioc_inspect", "content": "Check https://example.com and IP 8.8.8.8"},
    )
    assert r_ioc.status_code == 200
    assert "1" in r_ioc.json()["summary"]

    r_ssrf = client.post(
        "/api/capabilities/tools/run",
        json={"tool_id": "web_security_scan", "target": "http://127.0.0.1:8000", "authorized": True},
    )
    assert r_ssrf.status_code == 400


