from pathlib import Path

import pytest
from fastapi import HTTPException

from app.api.routes import _remove_owned_chat_document


class FakeStore:
    def __init__(self, items):
        self.items = list(items)

    def remove_where(self, predicate):
        before = len(self.items)
        self.items = [item for item in self.items if not predicate(item)]
        return before - len(self.items)


def item(document_id, owner):
    return {"text": "document content", "metadata": {"document_id": document_id, "owner": owner}}


def test_delete_removes_only_owned_file_and_chunks(tmp_path):
    document_id = "a" * 32
    own_file = tmp_path / f"chat_alice_{document_id}_notes.pdf"
    other_owner_file = tmp_path / f"chat_bob_{document_id}_notes.pdf"
    similar_id_file = tmp_path / f"chat_alice_{document_id}b_notes.pdf"
    for path in (own_file, other_owner_file, similar_id_file):
        path.write_text("test", encoding="utf-8")
    store = FakeStore([item(document_id, "alice"), item(document_id, "bob")])

    result = _remove_owned_chat_document(store, "alice", document_id, tmp_path)

    assert result == {"removed": 1, "files_removed": 1}
    assert not own_file.exists()
    assert other_owner_file.exists()
    assert similar_id_file.exists()
    assert len(store.items) == 1
    assert store.items[0]["metadata"]["owner"] == "bob"


def test_delete_rejects_unknown_or_unowned_document(tmp_path):
    document_id = "b" * 32
    foreign_file = tmp_path / f"chat_bob_{document_id}_private.pdf"
    foreign_file.write_text("private", encoding="utf-8")
    store = FakeStore([item(document_id, "bob")])

    with pytest.raises(HTTPException) as error:
        _remove_owned_chat_document(store, "alice", document_id, tmp_path)

    assert error.value.status_code == 404
    assert foreign_file.exists()
    assert len(store.items) == 1


def test_delete_rejects_malformed_document_id(tmp_path):
    store = FakeStore([item("not-a-uuid", "alice")])

    with pytest.raises(HTTPException) as error:
        _remove_owned_chat_document(store, "alice", "../private", tmp_path)

    assert error.value.status_code == 404
    assert len(store.items) == 1
