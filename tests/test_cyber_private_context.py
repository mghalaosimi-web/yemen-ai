"""Cybersecurity private-context retrieval must respect per-user lab writeups."""
from app.data import database


def test_cyber_lab_writeups_are_retrieved_only_for_their_owner(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "cyber-private-context.db"))
    monkeypatch.setattr(database, "is_turso_active", lambda: False)
    database.initialize_database()
    database.ensure_cyber_seed_data()

    lab_id = database.add_cyber_lab(
        title="Private writeup isolation fixture",
        category="Security",
        difficulty="beginner",
        objective="Verify that private lab notes stay with their owner.",
    )
    database.set_cyber_user_lab_progress(
        "alice", lab_id, status="solved", writeup="ALICE_PRIVATE_EVIDENCE_TOKEN"
    )
    database.set_cyber_user_lab_progress(
        "bob", lab_id, status="solved", writeup="BOB_PRIVATE_EVIDENCE_TOKEN"
    )

    alice_hits = database.search_cyber_private_context(
        "ALICE_PRIVATE_EVIDENCE_TOKEN", owner_username="alice"
    )
    bob_hits = database.search_cyber_private_context(
        "BOB_PRIVATE_EVIDENCE_TOKEN", owner_username="bob"
    )
    cross_hits = database.search_cyber_private_context(
        "ALICE_PRIVATE_EVIDENCE_TOKEN", owner_username="bob"
    )

    assert any("ALICE_PRIVATE_EVIDENCE_TOKEN" in item["text"] for item in alice_hits)
    assert any("BOB_PRIVATE_EVIDENCE_TOKEN" in item["text"] for item in bob_hits)
    assert not any("ALICE_PRIVATE_EVIDENCE_TOKEN" in item["text"] for item in cross_hits)
