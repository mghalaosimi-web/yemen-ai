import uuid

from app.data.database import (
    add_answer_feedback,
    clear_answer_feedback,
    clear_conversation,
    clear_memories,
    conversation_history,
    memory_stats,
    recent_memories,
    save_memory,
    save_message,
)


def test_clearing_conversation_also_deletes_its_memory_and_feedback():
    session_id = f"delete-test:{uuid.uuid4().hex}"
    save_message(session_id, "user", "Remember this temporary fact.")
    save_message(session_id, "assistant", "I will use it in this conversation.")
    save_memory(session_id, "context", "Temporary memory", 0.9)
    add_answer_feedback(session_id, "Question", "Answer", 2, "Temporary feedback")

    deleted_messages = clear_conversation(session_id)
    deleted_memories = clear_memories(session_id)
    deleted_feedback = clear_answer_feedback(session_id)

    assert deleted_messages == 2
    assert deleted_memories == 1
    assert deleted_feedback == 1
    assert conversation_history(session_id) == []
    assert recent_memories(session_id) == []
    assert memory_stats(session_id) == {"memories": 0, "feedback": 0}


def test_conversation_delete_is_scoped_to_authenticated_user():
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services.auth_service import create_token

    alice_session = "alice:shared-session"
    bob_session = "bob:shared-session"
    save_message(alice_session, "user", "Alice private message")
    save_memory(alice_session, "context", "Alice private memory", 0.9)
    add_answer_feedback(alice_session, "Question", "Answer", 3)
    save_message(bob_session, "user", "Bob private message")
    save_memory(bob_session, "context", "Bob private memory", 0.9)
    add_answer_feedback(bob_session, "Question", "Answer", 4)

    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('alice', 'user')}"}
    )
    response = client.delete("/api/conversations/shared-session")

    assert response.status_code == 200
    assert conversation_history(alice_session) == []
    assert recent_memories(alice_session) == []
    assert memory_stats(alice_session) == {"memories": 0, "feedback": 0}
    assert conversation_history(bob_session)[0]["content"] == "Bob private message"
    assert recent_memories(bob_session)[0]["content"] == "Bob private memory"
    assert memory_stats(bob_session) == {"memories": 1, "feedback": 1}
