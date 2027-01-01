"""Tests for Yemen AI Animation Studio, 16 skills, 12 open sources, and self-training."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_animation_studio_page_and_catalog(tmp_path, monkeypatch):
    import app.services.animation_studio as studio_mod

    monkeypatch.setattr(studio_mod, "_STATE_PATH", tmp_path / "anim_state.json")
    client = TestClient(app)

    r_page = client.get("/animation")
    assert r_page.status_code == 200
    assert "Yemen AI" in r_page.text
    assert "Animation Studio" in r_page.text

    r_ov = client.get("/api/animation/overview")
    assert r_ov.status_code == 200
    ov = r_ov.json()
    assert ov["skills_total"] >= 16
    assert ov["sources_total"] >= 12

    r_skills = client.get("/api/animation/skills")
    assert r_skills.status_code == 200
    assert len(r_skills.json()["skills"]) >= 16

    r_sources = client.get("/api/animation/sources")
    assert r_sources.status_code == 200
    assert len(r_sources.json()["sources"]) >= 12


def test_animation_generate_export_train_and_projects(tmp_path, monkeypatch):
    import app.services.animation_studio as studio_mod

    monkeypatch.setattr(studio_mod, "_STATE_PATH", tmp_path / "anim_state.json")
    client = TestClient(app)

    # 1. Generate animated scene from Arabic prompt
    r_gen = client.post(
        "/api/animation/generate",
        json={
            "prompt": "صاروخ ينطلق نحو القمر فوق جبال اليمن",
            "skill_id": "anticipation_follow",
            "style": "yemen_heritage",
            "duration_sec": 4.0,
            "fps": 30,
        },
    )
    assert r_gen.status_code == 200
    scene = r_gen.json()["scene"]
    assert scene["theme"] == "space"
    assert len(scene["layers"]) >= 3
    assert scene["svg_markup"].startswith("<svg")
    assert "<animate" in scene["svg_markup"]

    # 2. Re-compile edited scene to SVG
    scene["layers"].append(
        {
            "id": "extra_badge",
            "name": "نجمة إضافية",
            "type": "circle",
            "x": 150,
            "y": 150,
            "r": 12,
            "fill": "#f59e0b",
            "keyframes": [
                {"t": 0.0, "x": 150, "y": 150, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 1},
                {"t": 1.0, "x": 200, "y": 120, "scaleX": 1.2, "scaleY": 1.2, "rotate": 0, "opacity": 1},
            ],
        }
    )
    r_svg = client.post("/api/animation/export/svg", json={"scene": scene})
    assert r_svg.status_code == 200
    assert 'id="extra_badge"' in r_svg.json()["svg"]

    # 3. Save and list project
    r_save = client.post("/api/animation/projects", json={"scene": scene})
    assert r_save.status_code == 200
    r_list = client.get("/api/animation/projects")
    assert r_list.status_code == 200
    assert any(p["scene_id"] == scene["scene_id"] for p in r_list.json()["projects"])

    # 4. Self-train skill using curated/live sources
    r_train = client.post("/api/animation/train", json={"skill_id": "squash_stretch"})
    assert r_train.status_code == 200
    training = r_train.json()["training"]
    assert training["score"] == 100.0
    assert all(training["checks"].values())

    # 5. Batch sync all 12 sources and train all 16 skills
    r_sync_all = client.post("/api/animation/sources/sync-all")
    assert r_sync_all.status_code == 200
    assert r_sync_all.json()["total"] >= 12

    r_train_all = client.post("/api/animation/train-all")
    assert r_train_all.status_code == 200
    assert r_train_all.json()["trained_count"] >= 16
    assert r_train_all.json()["average_score"] == 100.0
