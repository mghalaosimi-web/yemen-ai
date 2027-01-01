"""Neon PostgreSQL adapter for heavy storage, tools, training, RAG, and audit logs.

Users, authentication, sessions, roles, subscriptions, isolated projects, and plugins
remain on the primary Turso/SQLite database (`app.data.database`).
When `NEON_DATABASE_URL` is unset or `psycopg` is unavailable, operations gracefully
report disabled so the platform never breaks.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger(__name__)

NEON_SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS knowledge (
        id BIGSERIAL PRIMARY KEY,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        source TEXT DEFAULT '',
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS datasets (
        id BIGSERIAL PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT DEFAULT '',
        filename TEXT DEFAULT '',
        status TEXT DEFAULT 'ready',
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ingestion_jobs (
        id BIGSERIAL PRIMARY KEY,
        dataset_id BIGINT,
        filename TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'processing',
        chunks INTEGER DEFAULT 0,
        error TEXT DEFAULT '',
        created_at TIMESTAMPTZ DEFAULT NOW(),
        completed_at TIMESTAMPTZ
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS training_runs (
        id BIGSERIAL PRIMARY KEY,
        dataset_id BIGINT,
        actor TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'queued',
        chunks INTEGER DEFAULT 0,
        error TEXT DEFAULT '',
        metrics JSONB DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ DEFAULT NOW(),
        completed_at TIMESTAMPTZ
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS training_reports (
        id BIGSERIAL PRIMARY KEY,
        run_id TEXT UNIQUE NOT NULL,
        documents_processed INTEGER DEFAULT 0,
        chunks_created INTEGER DEFAULT 0,
        concepts_created INTEGER DEFAULT 0,
        relationships_created INTEGER DEFAULT 0,
        bilingual_links_created INTEGER DEFAULT 0,
        duplicates_skipped INTEGER DEFAULT 0,
        conflicts_detected INTEGER DEFAULT 0,
        failures INTEGER DEFAULT 0,
        duration_seconds DOUBLE PRECISION DEFAULT 0.0,
        status TEXT DEFAULT 'completed',
        details_json JSONB DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS batch_training_jobs (
        id BIGSERIAL PRIMARY KEY,
        job_id TEXT UNIQUE NOT NULL,
        status TEXT DEFAULT 'pending',
        total_sources INTEGER DEFAULT 0,
        processed_sources INTEGER DEFAULT 0,
        successful_sources INTEGER DEFAULT 0,
        failed_sources INTEGER DEFAULT 0,
        current_source TEXT DEFAULT '',
        started_at TIMESTAMPTZ DEFAULT NOW(),
        updated_at TIMESTAMPTZ DEFAULT NOW(),
        completed_at TIMESTAMPTZ
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS graph_nodes (
        id BIGSERIAL PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        node_type TEXT NOT NULL DEFAULT 'concept',
        metadata JSONB DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS graph_edges (
        id BIGSERIAL PRIMARY KEY,
        source_id BIGINT NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
        target_id BIGINT NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
        relation TEXT NOT NULL DEFAULT 'related_to',
        weight DOUBLE PRECISION DEFAULT 1.0,
        metadata JSONB DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ DEFAULT NOW(),
        UNIQUE (source_id, target_id, relation)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cyber_knowledge (
        id BIGSERIAL PRIMARY KEY,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        source_type TEXT DEFAULT 'reference',
        source_url TEXT DEFAULT '',
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tool_execution_reports (
        id BIGSERIAL PRIMARY KEY,
        owner TEXT NOT NULL,
        tool_name TEXT NOT NULL,
        target TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'completed',
        summary TEXT DEFAULT '',
        result_json JSONB DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS activities (
        id BIGSERIAL PRIMARY KEY,
        portal TEXT NOT NULL,
        action TEXT NOT NULL,
        details TEXT DEFAULT '',
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS system_events (
        id BIGSERIAL PRIMARY KEY,
        level TEXT NOT NULL DEFAULT 'info',
        event TEXT NOT NULL,
        details TEXT DEFAULT '',
        created_at TIMESTAMPTZ DEFAULT NOW()
    )
    """,
)


def neon_url() -> str:
    return (os.getenv("NEON_DATABASE_URL") or "").strip()


def is_neon_configured() -> bool:
    url = neon_url()
    return url.startswith(("postgres://", "postgresql://"))


@contextmanager
def connect_neon() -> Iterator[Any]:
    url = neon_url()
    if not is_neon_configured():
        raise RuntimeError("NEON_DATABASE_URL is not configured.")
    import psycopg  # type: ignore[import-not-found]

    conn = psycopg.connect(url, connect_timeout=10)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_neon_schema() -> dict[str, Any]:
    if not is_neon_configured():
        return {"enabled": False, "tables_created": 0}
    try:
        with connect_neon() as conn, conn.cursor() as cur:
            for stmt in NEON_SCHEMA_STATEMENTS:
                cur.execute(stmt)
        return {"enabled": True, "tables_created": len(NEON_SCHEMA_STATEMENTS)}
    except (OSError, RuntimeError, ImportError) as exc:
        logger.warning("Neon schema initialization failed: %s", exc)
        return {"enabled": False, "error": str(exc)}
