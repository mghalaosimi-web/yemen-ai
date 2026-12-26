from uuid import uuid4

from fastapi.testclient import TestClient

import app.api.routes as routes
from app.data.database import clear_answer_feedback, clear_memories, recent_memories
from app.main import app
from app.services.ai_service import ai_service
from app.services.auth_service import create_token


def test_feedback_correction_is_saved_only_in_the_authenticated_session(monkeypatch):
    username = "feedback_" + uuid4().hex[:12]
    session_id = "session-" + uuid4().hex[:12]
    session_key = f"{username}:{session_id}"
    notes = "التصحيح الصحيح هو أن الإجابة تحتاج إلى توضيح أدق."

    def reject_global_write(*args, **kwargs):
        raise AssertionError("Private feedback must never be written to global knowledge")

    monkeypatch.setattr(routes, "add_knowledge", reject_global_write)
    monkeypatch.setattr(ai_service.intelligence.rag.store, "add", reject_global_write)

    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token(username, 'user')}"}
    )
    response = client.post(
        "/api/chat/feedback",
        json={
            "session_id": session_id,
            "message": "سؤال",
            "answer": "جواب",
            "rating": 2,
            "notes": notes,
        },
    )

    try:
        assert response.status_code == 200
        assert response.json()["saved"] is True
        assert response.json()["learned_correction"] is True

        own_memories = recent_memories(session_key)
        assert any(item["content"] == notes for item in own_memories)
        assert recent_memories(f"another-user:{session_id}") == []
    finally:
        clear_memories(session_key)
        clear_answer_feedback(session_key)


def test_feedback_without_an_explicit_correction_does_not_create_memory():
    username = "feedback_" + uuid4().hex[:12]
    session_id = "session-" + uuid4().hex[:12]
    session_key = f"{username}:{session_id}"
    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token(username, 'user')}"}
    )

    response = client.post(
        "/api/chat/feedback",
        json={
            "session_id": session_id,
            "message": "سؤال",
            "answer": "جواب",
            "rating": 2,
            "notes": "سيئ",
        },
    )

    try:
        assert response.status_code == 200
        assert response.json()["learned_correction"] is False
        assert recent_memories(session_key) == []
    finally:
        clear_memories(session_key)
        clear_answer_feedback(session_key)
