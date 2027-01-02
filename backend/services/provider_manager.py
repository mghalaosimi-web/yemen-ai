from __future__ import annotations

import base64
import hashlib
import hmac
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.data.database import connect

# Default Capability Matrix
DEFAULT_CAPABILITIES: List[Dict[str, Any]] = [
    {
        "provider": "gemini",
        "model": "gemini-2.5-flash",
        "supports_tools": True,
        "supports_vision": True,
        "supports_audio": True,
        "supports_streaming": True,
        "max_context": 1_000_000,
        "cost_tier": "free",
        "enabled": True,
    },
    {
        "provider": "gemini",
        "model": "gemini-2.5-pro",
        "supports_tools": True,
        "supports_vision": True,
        "supports_audio": True,
        "supports_streaming": True,
        "max_context": 1_000_000,
        "cost_tier": "paid",
        "enabled": True,
    },
    {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "supports_tools": True,
        "supports_vision": True,
        "supports_audio": False,
        "supports_streaming": True,
        "max_context": 128_000,
        "cost_tier": "low",
        "enabled": True,
    },
    {
        "provider": "openai",
        "model": "gpt-4o",
        "supports_tools": True,
        "supports_vision": True,
        "supports_audio": True,
        "supports_streaming": True,
        "max_context": 128_000,
        "cost_tier": "paid",
        "enabled": True,
    },
    {
        "provider": "anthropic",
        "model": "claude-3-5-sonnet",
        "supports_tools": True,
        "supports_vision": True,
        "supports_audio": False,
        "supports_streaming": True,
        "max_context": 200_000,
        "cost_tier": "paid",
        "enabled": True,
    },
    {
        "provider": "groq",
        "model": "llama-3.3-70b-versatile",
        "supports_tools": True,
        "supports_vision": False,
        "supports_audio": False,
        "supports_streaming": True,
        "max_context": 128_000,
        "cost_tier": "free",
        "enabled": True,
    },
    {
        "provider": "openrouter",
        "model": "openrouter/auto",
        "supports_tools": True,
        "supports_vision": False,
        "supports_audio": False,
        "supports_streaming": True,
        "max_context": 128_000,
        "cost_tier": "low",
        "enabled": True,
    },
    {
        "provider": "ollama",
        "model": "llama3.2",
        "supports_tools": False,
        "supports_vision": False,
        "supports_audio": False,
        "supports_streaming": True,
        "max_context": 8_192,
        "cost_tier": "free",
        "enabled": False,  # Disabled unless OLLAMA_BASE_URL is configured
    },
]


def _get_encryption_key_bytes() -> bytes:
    raw = os.environ.get("PROVIDER_ENCRYPTION_KEY", "").strip()
    if not raw:
        # Fallback only for local/test environments; never uses YAI_SECRET_KEY
        raw = "yemen-ai-local-provider-encryption-key-v1"
    return hashlib.sha256(raw.encode("utf-8")).digest()


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_api_key(plaintext: str) -> str:
    if not plaintext or not plaintext.strip():
        raise ValueError("API key must not be empty")
    key = _get_encryption_key_bytes()
    nonce = os.urandom(16)
    pt_bytes = plaintext.strip().encode("utf-8")
    stream = _keystream(key, nonce, len(pt_bytes))
    ct = bytes(a ^ b for a, b in zip(pt_bytes, stream))
    tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ct).decode("ascii")


def decrypt_api_key(token: str) -> str:
    key = _get_encryption_key_bytes()
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    if len(raw) < 48:
        raise ValueError("Invalid encrypted key payload")
    nonce = raw[:16]
    tag = raw[16:48]
    ct = raw[48:]
    expected_tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Encrypted key integrity check failed")
    stream = _keystream(key, nonce, len(ct))
    pt = bytes(a ^ b for a, b in zip(ct, stream))
    return pt.decode("utf-8")


def mask_api_key(plaintext: str) -> str:
    s = (plaintext or "").strip()
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}...{s[-4:]}"


def is_ollama_available() -> bool:
    return bool(os.environ.get("OLLAMA_BASE_URL", "").strip())


def seed_default_capabilities() -> None:
    ollama_on = is_ollama_available()
    with connect() as conn:
        for cap in DEFAULT_CAPABILITIES:
            enabled = 1 if (cap["provider"] != "ollama" or ollama_on) and cap["enabled"] else 0
            conn.execute(
                """
                INSERT INTO provider_capabilities
                (provider, model, supports_tools, supports_vision, supports_audio, supports_streaming, max_context, cost_tier, enabled)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider, model) DO UPDATE SET
                    supports_tools=excluded.supports_tools,
                    supports_vision=excluded.supports_vision,
                    supports_audio=excluded.supports_audio,
                    supports_streaming=excluded.supports_streaming,
                    max_context=excluded.max_context,
                    cost_tier=excluded.cost_tier,
                    enabled=excluded.enabled
                """,
                (
                    cap["provider"],
                    cap["model"],
                    1 if cap["supports_tools"] else 0,
                    1 if cap["supports_vision"] else 0,
                    1 if cap["supports_audio"] else 0,
                    1 if cap["supports_streaming"] else 0,
                    int(cap["max_context"]),
                    cap["cost_tier"],
                    enabled,
                ),
            )
        conn.commit()


def save_provider_key(
    *,
    provider: str,
    api_key: str,
    owner_scope: str,
    user_id: str,
    priority: int = 10,
) -> Dict[str, Any]:
    scope = "admin" if owner_scope == "admin" else "user"
    effective_user_id = "" if scope == "admin" else str(user_id)
    key_id = str(uuid.uuid4())
    encrypted = encrypt_api_key(api_key)
    masked = mask_api_key(api_key)
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO provider_keys
            (id, owner_scope, user_id, provider, encrypted_key, masked_key, priority, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (key_id, scope, effective_user_id, provider.lower().strip(), encrypted, masked, int(priority)),
        )
        conn.commit()
    return {
        "id": key_id,
        "owner_scope": scope,
        "provider": provider.lower().strip(),
        "masked_key": masked,
        "priority": int(priority),
        "is_active": True,
        "last_test_status": "untested",
    }


def list_provider_keys(*, user_id: str, is_admin: bool = False) -> List[Dict[str, Any]]:
    with connect() as conn:
        if is_admin:
            rows = conn.execute(
                """
                SELECT id, owner_scope, user_id, provider, masked_key, priority, is_active, last_test_status, last_tested_at, created_at
                FROM provider_keys
                WHERE owner_scope='admin' OR user_id=?
                ORDER BY priority ASC, created_at DESC
                """,
                (str(user_id),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, owner_scope, user_id, provider, masked_key, priority, is_active, last_test_status, last_tested_at, created_at
                FROM provider_keys
                WHERE owner_scope='user' AND user_id=?
                ORDER BY priority ASC, created_at DESC
                """,
                (str(user_id),),
            ).fetchall()
    return [
        {
            "id": r["id"],
            "owner_scope": r["owner_scope"],
            "provider": r["provider"],
            "masked_key": r["masked_key"],
            "priority": r["priority"],
            "is_active": bool(r["is_active"]),
            "last_test_status": r["last_test_status"],
            "last_tested_at": r["last_tested_at"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_provider_key(*, key_id: str, user_id: str, is_admin: bool = False) -> bool:
    with connect() as conn:
        if is_admin:
            cur = conn.execute(
                "DELETE FROM provider_keys WHERE id=? AND (owner_scope='admin' OR user_id=?)",
                (key_id, str(user_id)),
            )
        else:
            cur = conn.execute(
                "DELETE FROM provider_keys WHERE id=? AND owner_scope='user' AND user_id=?",
                (key_id, str(user_id)),
            )
        conn.commit()
        return cur.rowcount > 0


def test_provider_key(*, key_id: str, user_id: str, is_admin: bool = False) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        if is_admin:
            row = conn.execute(
                "SELECT * FROM provider_keys WHERE id=? AND (owner_scope='admin' OR user_id=?)",
                (key_id, str(user_id)),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM provider_keys WHERE id=? AND owner_scope='user' AND user_id=?",
                (key_id, str(user_id)),
            ).fetchone()
        if not row:
            return None
        try:
            decrypted = decrypt_api_key(row["encrypted_key"])
            status = "valid_format" if len(decrypted) >= 8 else "invalid_format"
        except Exception:
            status = "decryption_error"
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE provider_keys SET last_test_status=?, last_tested_at=? WHERE id=?",
            (status, now_iso, key_id),
        )
        conn.commit()
    return {
        "id": key_id,
        "provider": row["provider"],
        "masked_key": row["masked_key"],
        "last_test_status": status,
        "last_tested_at": now_iso,
    }


def list_capabilities() -> List[Dict[str, Any]]:
    seed_default_capabilities()
    ollama_on = is_ollama_available()
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM provider_capabilities ORDER BY provider ASC, max_context DESC"
        ).fetchall()
    result = []
    for r in rows:
        enabled = bool(r["enabled"]) and (r["provider"] != "ollama" or ollama_on)
        result.append(
            {
                "provider": r["provider"],
                "model": r["model"],
                "supports_tools": bool(r["supports_tools"]),
                "supports_vision": bool(r["supports_vision"]),
                "supports_audio": bool(r["supports_audio"]),
                "supports_streaming": bool(r["supports_streaming"]),
                "max_context": int(r["max_context"]),
                "cost_tier": r["cost_tier"],
                "enabled": enabled,
            }
        )
    return result


def select_provider_with_failover(
    *,
    requires_tools: bool = False,
    requires_vision: bool = False,
    requires_audio: bool = False,
    min_context: int = 0,
    preferred_provider: Optional[str] = None,
    circuit_breaker: Any = None,
) -> Optional[Dict[str, Any]]:
    caps = [c for c in list_capabilities() if c["enabled"]]
    matching: List[Dict[str, Any]] = []
    for c in caps:
        if requires_tools and not c["supports_tools"]:
            continue
        if requires_vision and not c["supports_vision"]:
            continue
        if requires_audio and not c["supports_audio"]:
            continue
        if c["max_context"] < min_context:
            continue
        if circuit_breaker is not None and hasattr(circuit_breaker, "is_open"):
            if circuit_breaker.is_open(c["provider"]):
                continue
        matching.append(c)

    if not matching:
        return None

    if preferred_provider:
        for c in matching:
            if c["provider"] == preferred_provider.lower().strip():
                return c

    return matching[0]
