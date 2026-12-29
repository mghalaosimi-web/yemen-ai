"""Lightweight sqlite3-compatible adapter for Turso (libSQL) over Hrana HTTP v2."""
from __future__ import annotations

import base64
import math
import sqlite3
import threading
import urllib.parse
from typing import Any, Iterable, Sequence

import httpx

_CLIENT_LOCK = threading.Lock()
_HTTP_CLIENT: httpx.Client | None = None


def _get_client() -> httpx.Client:
    global _HTTP_CLIENT
    with _CLIENT_LOCK:
        if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
            _HTTP_CLIENT = httpx.Client(
                timeout=20.0,
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return _HTTP_CLIENT


def turso_pipeline_url(raw_url: str) -> str:
    """Convert libsql:// or https:// Turso URL into the Hrana /v2/pipeline HTTPS endpoint."""
    cleaned = str(raw_url or "").strip()
    if not cleaned:
        raise ValueError("Empty Turso database URL")
    if cleaned.startswith("libsql://"):
        cleaned = "https://" + cleaned[len("libsql://"):]
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Turso URL must use libsql:// or https:// with a valid host")
    base_path = parsed.path.rstrip("/")
    if base_path.endswith("/v2/pipeline"):
        path = base_path
    else:
        path = f"{base_path}/v2/pipeline"
    return urllib.parse.urlunsplit(("https", parsed.netloc, path, "", ""))


def _encode_arg(val: Any) -> dict[str, Any]:
    if val is None:
        return {"type": "null"}
    if isinstance(val, bool):
        return {"type": "integer", "value": "1" if val else "0"}
    if isinstance(val, int):
        return {"type": "integer", "value": str(val)}
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            raise ValueError("Non-finite float cannot be stored in SQLite/Turso")
        return {"type": "float", "value": val}
    if isinstance(val, (bytes, bytearray, memoryview)):
        return {"type": "blob", "base64": base64.b64encode(bytes(val)).decode("ascii")}
    return {"type": "text", "value": str(val)}


def _decode_cell(cell: dict[str, Any]) -> Any:
    ctype = cell.get("type")
    if ctype == "null":
        return None
    if ctype == "integer":
        return int(cell["value"])
    if ctype == "float":
        return float(cell["value"])
    if ctype == "blob":
        return base64.b64decode(cell.get("base64") or "")
    return cell.get("value", "")


class TursoRow(dict):
    """Row supporting both dict key access (row['col'], dict(row)) and tuple index access (row[0])."""

    def __init__(self, columns: Sequence[str], values: Sequence[Any]) -> None:
        super().__init__(zip(columns, values, strict=False))
        self._values = tuple(values)

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, (int, slice)):
            return self._values[key]
        return super().__getitem__(key)


class TursoCursor:
    def __init__(
        self,
        rows: list[TursoRow] | None = None,
        lastrowid: int | None = None,
        rowcount: int = -1,
    ) -> None:
        self._rows = rows or []
        self._idx = 0
        self.lastrowid = lastrowid
        self.rowcount = rowcount

    def fetchone(self) -> TursoRow | None:
        if self._idx >= len(self._rows):
            return None
        row = self._rows[self._idx]
        self._idx += 1
        return row

    def fetchall(self) -> list[TursoRow]:
        if self._idx == 0:
            self._idx = len(self._rows)
            return list(self._rows)
        rest = self._rows[self._idx:]
        self._idx = len(self._rows)
        return rest


def split_sql_statements(script: str) -> list[str]:
    """Split a SQL script into individual statements outside quotes and comments."""
    statements: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(script)
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False

    while i < n:
        ch = script[i]
        nxt = script[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                buf.append(ch)
            i += 1
            continue

        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
            else:
                i += 1
            continue

        if not in_single and not in_double:
            if ch == "-" and nxt == "-":
                in_line_comment = True
                i += 2
                continue
            if ch == "/" and nxt == "*":
                in_block_comment = True
                i += 2
                continue

        if ch == "'" and not in_double:
            buf.append(ch)
            if in_single and nxt == "'":
                buf.append(nxt)
                i += 2
                continue
            in_single = not in_single
            i += 1
            continue

        if ch == '"' and not in_single:
            buf.append(ch)
            if in_double and nxt == '"':
                buf.append(nxt)
                i += 2
                continue
            in_double = not in_double
            i += 1
            continue

        if ch == ";" and not in_single and not in_double:
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


class TursoConnection:
    """Drop-in subset of sqlite3.Connection backed by Turso Hrana HTTP v2."""

    def __init__(self, database_url: str, auth_token: str) -> None:
        self._endpoint = turso_pipeline_url(database_url)
        self._auth_token = str(auth_token or "").strip()
        if not self._auth_token:
            raise ValueError("Empty Turso auth token")
        self.row_factory: Any = None

    def _run_pipeline(self, stmts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not stmts:
            return []
        requests = [{"type": "execute", "stmt": stmt} for stmt in stmts]
        requests.append({"type": "close"})
        resp = _get_client().post(
            self._endpoint,
            headers={
                "Authorization": f"Bearer {self._auth_token}",
                "Content-Type": "application/json",
            },
            json={"requests": requests},
        )
        resp.raise_for_status()
        payload = resp.json()
        results = payload.get("results") or []
        parsed: list[dict[str, Any]] = []
        for item in results:
            if item.get("type") == "error":
                err = item.get("error") or {}
                msg = str(err.get("message") or "Turso query error")
                code = str(err.get("code") or "")
                upper = f"{code} {msg}".upper()
                if "CONSTRAINT" in upper or "UNIQUE" in upper:
                    raise sqlite3.IntegrityError(msg)
                raise sqlite3.OperationalError(msg)
            resp_obj = item.get("response") or {}
            if resp_obj.get("type") == "execute":
                parsed.append(resp_obj.get("result") or {})
        return parsed

    @staticmethod
    def _to_cursor(result: dict[str, Any]) -> TursoCursor:
        cols = [str(c.get("name") or f"col_{idx}") for idx, c in enumerate(result.get("cols") or [])]
        raw_rows = result.get("rows") or []
        rows = [TursoRow(cols, [_decode_cell(cell) for cell in raw_row]) for raw_row in raw_rows]
        last_id_raw = result.get("last_insert_rowid")
        lastrowid = int(last_id_raw) if last_id_raw is not None else None
        rowcount = int(result.get("affected_row_count", -1))
        return TursoCursor(rows=rows, lastrowid=lastrowid, rowcount=rowcount)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> TursoCursor:
        stmt: dict[str, Any] = {"sql": sql}
        if params:
            stmt["args"] = [_encode_arg(p) for p in params]
        results = self._run_pipeline([stmt])
        return self._to_cursor(results[0] if results else {})

    def executemany(self, sql: str, seq_of_params: Iterable[Sequence[Any]]) -> TursoCursor:
        stmts = [{"sql": sql, "args": [_encode_arg(p) for p in params]} for params in seq_of_params]
        if not stmts:
            return TursoCursor(rowcount=0)
        results = self._run_pipeline(stmts)
        total_affected = sum(max(0, int(r.get("affected_row_count", 0))) for r in results)
        last_id = results[-1].get("last_insert_rowid") if results else None
        return TursoCursor(
            lastrowid=int(last_id) if last_id is not None else None,
            rowcount=total_affected,
        )

    def executescript(self, script: str) -> TursoCursor:
        statements = split_sql_statements(script)
        if not statements:
            return TursoCursor(rowcount=0)
        # Chunk large scripts into batches of 50 statements per pipeline request.
        last_res: dict[str, Any] = {}
        for idx in range(0, len(statements), 50):
            chunk = [{"sql": s} for s in statements[idx: idx + 50]]
            results = self._run_pipeline(chunk)
            if results:
                last_res = results[-1]
        return self._to_cursor(last_res)

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None

    def close(self) -> None:
        return None

    def __enter__(self) -> TursoConnection:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        return False
