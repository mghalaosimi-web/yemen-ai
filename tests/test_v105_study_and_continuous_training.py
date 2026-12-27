import os
import pytest
import tempfile
import uuid
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.services.intelligence_provider import get_intelligence
from backend.training.continuous_worker import ContinuousTrainingWorker
from backend.ai.factory import get_ai_provider


client = TestClient(app)


def _login(username: str) -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": "YemenAI2026!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_topic_switch_does_not_stick_to_previous_subject():
    if os.getenv('YEMEN_AI_LIVE_EXTERNAL_TESTS') != '1':
        pytest.skip('Chat topic-switch integration requires explicitly enabled external Gemini credentials.')
    h = _login("admin")
    sid = f"topic_switch_{uuid.uuid4().hex[:8]}"

    r1 = client.post("/api/chat", json={"message": "حدثني عن اليمن", "session_id": sid}, headers=h)
    assert r1.status_code == 200
    assert "اليمن" in r1.json()["reply"]

    # Explicit new topic must NOT return Yemen answer
    r2 = client.post("/api/chat", json={"message": "ما هو FastAPI؟", "session_id": sid}, headers=h)
    assert r2.status_code == 200
    reply2 = r2.json()["reply"]
    assert "اليمن دولة تقع في جنوب غرب" not in reply2
    assert "fastapi" in reply2.lower() or "python" in reply2.lower() or "api" in reply2.lower()


def test_continuous_training_worker_auto_indexes_new_files():
    with tempfile.TemporaryDirectory() as tmp:
        watch = Path(tmp)
        marker = f"AUTO_LEARN_{uuid.uuid4().hex[:8]}"
        (watch / "lecture1.md").write_text(f"# محاضرة شبكات\nبروتوكول {marker} يستخدم في المذاكرة الجامعية.", encoding="utf-8")

        worker = ContinuousTrainingWorker(get_intelligence(), watch_dirs=[watch], interval_seconds=60)
        res1 = worker.scan_once()
        assert res1["files_indexed"] == 1
        assert res1["chunks_added"] >= 1

        # Second scan without changes skips already-indexed file
        res2 = worker.scan_once()
        assert res2["files_indexed"] == 0


def test_shared_college_study_library_accessible_to_students():
    trainer_h = _login("trainer")
    student_h = _login("user")
    marker = f"COURSE_ALG_{uuid.uuid4().hex[:6]}"

    r_create = client.post(
        "/api/study/courses",
        json={
            "subject": "الخوارزميات",
            "title": f"محاضرة الفرز {marker}",
            "content": f"خوارزمية Merge Sort تعمل بتعقيد زمني O(n log n) وتستخدم مبدأ فرق تسد ({marker}).",
        },
        headers=trainer_h,
    )
    assert r_create.status_code == 200

    # Student can list and study from shared college library
    r_list = client.get("/api/study/courses", params={"subject": "الخوارزميات"}, headers=student_h)
    assert r_list.status_code == 200
    assert any(marker in c["title"] for c in r_list.json()["courses"])


def test_hybrid_provider_cloud_and_local_fallback():
    prov = get_ai_provider({"provider": "hybrid"})
    st = prov.status()
    assert st["provider"] == "hybrid"
    assert st["mode"] == "hybrid_cloud_local"
    assert "cloud" in st and "local" in st
