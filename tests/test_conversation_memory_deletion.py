import uuid

from app.data.database import (
    add_answer_feedback,
    clear_conversation,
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

    assert deleted_messages == 2
    assert conversation_history(session_id) == []
    assert recent_memories(session_id) == []
    assert memory_stats(session_id) == {"memories": 0, "feedback": 0}
