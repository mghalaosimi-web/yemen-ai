from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.data import database
from app.data.turso_adapter import (
    TursoConnection,
    TursoRow,
    split_sql_statements,
    turso_pipeline_url,
)


def test_turso_pipeline_url_and_validation():
    assert (
        turso_pipeline_url("libsql://yemen-ai-db-mghalaosimi-web.aws-eu-central-1.turso.io")
        == "https://yemen-ai-db-mghalaosimi-web.aws-eu-central-1.turso.io/v2/pipeline"
    )
    assert (
        turso_pipeline_url("https://example.turso.io/v2/pipeline")
        == "https://example.turso.io/v2/pipeline"
    )
    with pytest.raises(ValueError):
        turso_pipeline_url("http://insecure.turso.io")


def test_split_sql_statements_ignores_semicolons_in_quotes_and_comments():
    sql = """
    -- comment ; ignored
    CREATE TABLE IF NOT EXISTS demo(id INTEGER PRIMARY KEY, txt TEXT DEFAULT 'a;b');
    /* block ; comment */
    INSERT INTO demo(txt) VALUES ('hello;world');
    """
    stmts = split_sql_statements(sql)
    assert len(stmts) == 2
    assert stmts[0].startswith("CREATE TABLE")
    assert "'hello;world'" in stmts[1]


def test_turso_row_supports_dict_and_index_access():
    row = TursoRow(["id", "name"], [42, "Sanaa"])
    assert row["id"] == 42
    assert row["name"] == "Sanaa"
    assert row[0] == 42
    assert row[1] == "Sanaa"
    assert dict(row) == {"id": 42, "name": "Sanaa"}


def test_turso_connection_execute_executescript_and_integrity_error(monkeypatch):
    seen_payloads: list[dict] = []

    class _FakeResp:
        def __init__(self, data: dict):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    class _FakeClient:
        def post(self, url, headers=None, json=None):
            seen_payloads.append({"url": url, "headers": headers, "json": json})
            sql0 = json["requests"][0]["stmt"]["sql"]
            if "DUPLICATE" in sql0:
                return _FakeResp({
                    "results": [{"type": "error", "error": {"code": "SQLITE_CONSTRAINT", "message": "UNIQUE constraint failed"}}],
                })
            return _FakeResp({
                "results": [
                    {
                        "type": "ok",
                        "response": {
                            "type": "execute",
                            "result": {
                                "cols": [{"name": "id"}, {"name": "title"}],
                                "rows": [[{"type": "integer", "value": "7"}, {"type": "text", "value": "Yemen AI"}]],
                                "affected_row_count": 1,
                                "last_insert_rowid": "7",
                            },
                        },
                    },
                    {"type": "ok", "response": {"type": "close"}},
                ]
            })

    monkeypatch.setattr("app.data.turso_adapter._get_client", lambda: _FakeClient())
    conn = TursoConnection("libsql://demo.turso.io", "tok-123")
    cur = conn.execute("SELECT id, title FROM items WHERE id = ?", (7,))
    row = cur.fetchone()
    assert row is not None
    assert row["id"] == 7
    assert row[1] == "Yemen AI"
    assert cur.lastrowid == 7

    conn.executescript("CREATE TABLE a(x INT); INSERT INTO a VALUES (1);")
    assert len(seen_payloads[-1]["json"]["requests"]) == 3  # 2 stmts + close

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO DUPLICATE VALUES (1)")


def test_is_turso_active_respects_test_isolation(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://demo.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "tok-123")
    monkeypatch.setenv("YEMEN_AI_ENV", "production")
    monkeypatch.setattr(database, "DB_PATH", database._DEFAULT_DB_PATH)
    assert database.is_turso_active() is True

    # Test DB_PATH override forces local sqlite3 isolation
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "isolated.db")
    assert database.is_turso_active() is False
