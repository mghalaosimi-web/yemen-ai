from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.data.database import save_message

def test_guest_can_list_open_and_delete_only_own_conversations():
    client = TestClient(app)
    guest_id = uuid4().hex
    client.cookies.set("yemen_ai_guest", guest_id)
    session_id = "chat-" + uuid4().hex[:12]
    save_message(f"guest_{guest_id}:{session_id}", "user", "سؤالي التجريبي")
    listing = client.get("/api/conversations")
    assert listing.status_code == 200
    assert any(item["id"] == session_id for item in listing.json()["conversations"])
    history = client.get(f"/api/conversations/{session_id}")
    assert history.status_code == 200
    assert history.json()[0]["content"] == "سؤالي التجريبي"
    other = TestClient(app)
    other.cookies.set("yemen_ai_guest", uuid4().hex)
    assert other.get(f"/api/conversations/{session_id}").json() == []
    deleted = client.delete(f"/api/conversations/{session_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] == 1

def test_registered_user_can_list_and_open_conversations():
    client = TestClient(app)
    username = "history_" + uuid4().hex[:12]
    registered = client.post("/api/auth/register", json={"username": username, "password": "FreeTrial!2026"})
    assert registered.status_code == 200
    session_id = "chat-" + uuid4().hex[:12]
    save_message(f"{username}:{session_id}", "user", "حفظ المحادثة للحساب")
    listing = client.get("/api/conversations")
    assert listing.status_code == 200
    assert any(item["id"] == session_id for item in listing.json()["conversations"])
    history = client.get(f"/api/conversations/{session_id}")
    assert history.status_code == 200
    assert history.json()[0]["content"] == "حفظ المحادثة للحساب"

def test_guest_conversations_transfer_to_new_account():
    client = TestClient(app)
    guest_id = uuid4().hex
    client.cookies.set("yemen_ai_guest", guest_id)
    session_id = "chat-" + uuid4().hex[:12]
    save_message(f"guest_{guest_id}:{session_id}", "user", "محادثة قبل التسجيل")
    username = "transfer_" + uuid4().hex[:12]
    response = client.post("/api/auth/register", json={"username": username, "password": "FreeTrial!2026"})
    assert response.status_code == 200
    assert any(item["id"] == session_id for item in client.get("/api/conversations").json()["conversations"])
    assert client.get(f"/api/conversations/{session_id}").json()[0]["content"] == "محادثة قبل التسجيل"

def test_chat_workspace_exposes_conversation_controls():
    client = TestClient(app)
    page = client.get("/assistant")
    assert page.status_code == 200
    for marker in ('id="toggleSidebarBtn"', 'id="newChatBtn"', 'id="sidebarList"', 'id="chatSearchInput"', 'id="settingsView"', 'id="composerInput"', 'id="sendBtn"'):
        assert marker in page.text

def test_conversation_list_uses_exact_username_prefix():
    client = TestClient(app)
    first = "member_" + uuid4().hex[:8]
    second = "memberX" + first.split("_", 1)[1]
    assert client.post("/api/auth/register", json={"username": first, "password": "FreeTrial!2026"}).status_code == 200
    session_id = "chat-" + uuid4().hex[:12]
    save_message(f"{first}:{session_id}", "user", "محادثة العضو الأول")
    save_message(f"{second}:{session_id}", "user", "محادثة العضو الثاني")
    listing = client.get("/api/conversations").json()["conversations"]
    assert [item["id"] for item in listing] == [session_id]
    assert client.get(f"/api/conversations/{session_id}").json()[0]["content"] == "محادثة العضو الأول"
