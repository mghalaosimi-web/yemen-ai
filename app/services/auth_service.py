from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import json
import logging
import os
import threading
import uuid
from fastapi import HTTPException
from app.core.config import SECRET_KEY, TOKEN_TTL_MINUTES
from app.data import database as _db

logger = logging.getLogger(__name__)


def is_jti_revoked(jti: str) -> bool:
    """Fail-closed JTI revocation check: return True if revoked or if DB lookup fails."""
    try:
        return bool(_db.is_jti_revoked(jti))
    except Exception as exc:
        logger.error("Token revocation DB check failed (fail-closed) for jti=%s: %s", jti, exc)
        return True


def revoke_jti(jti: str, exp: int, now_ts: int) -> None:
    _db.revoke_jti(jti, exp, now_ts)


_LEGACY_SALT = b'yemen-ai-v4'
_PBKDF2_ITERS = 260000
_REVOKED_LOCK = threading.Lock()
_REVOKED_TOKENS: dict[str, int] = {}  # jti -> exp timestamp


def hash_password(v: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a unique 16-byte random salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac('sha256', v.encode('utf-8'), salt, _PBKDF2_ITERS).hex()
    return f'pbkdf2_sha256${_PBKDF2_ITERS}${salt.hex()}${digest}'


def verify_password(v: str, h: str) -> bool:
    """Verify a password against either per-user salted PBKDF2 or legacy v4 hashes."""
    if not h:
        return False
    if h.startswith('pbkdf2_sha256$'):
        try:
            _, iters_str, salt_hex, expected = h.split('$', 3)
            digest = hashlib.pbkdf2_hmac(
                'sha256',
                v.encode('utf-8'),
                bytes.fromhex(salt_hex),
                int(iters_str),
            ).hex()
            return hmac.compare_digest(digest, expected)
        except Exception:
            return False
    # Backward-compatible verification for legacy unsalted/static-salt hashes
    legacy_digest = hashlib.pbkdf2_hmac('sha256', v.encode('utf-8'), _LEGACY_SALT, 200000).hex()
    return hmac.compare_digest(legacy_digest, h)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b'=').decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))


def _prune_revoked(now_ts: int) -> None:
    expired = [jti for jti, exp in _REVOKED_TOKENS.items() if exp < now_ts]
    for jti in expired:
        _REVOKED_TOKENS.pop(jti, None)


def create_token(username: str, role: str, ttl_minutes: int | None = None) -> str:
    now = datetime.now(timezone.utc)
    ttl = max(1, int(ttl_minutes)) if ttl_minutes is not None else TOKEN_TTL_MINUTES
    payload = {
        'sub': username,
        'role': role,
        'jti': uuid.uuid4().hex,
        'iat': int(now.timestamp()),
        'exp': int((now + timedelta(minutes=ttl)).timestamp()),
    }
    body = _b64(json.dumps(payload, separators=(',', ':')).encode())
    sig = _b64(hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest())
    return body + '.' + sig


def revoke_token(value: str | None) -> bool:
    """Revoke a valid token immediately so logout invalidates Bearer tokens too."""
    if not value:
        return False
    try:
        payload = decode_token(value)
    except HTTPException:
        return False
    jti = payload.get('jti')
    exp = int(payload.get('exp', 0))
    if not jti:
        return False
    now_ts = int(datetime.now(timezone.utc).timestamp())
    with _REVOKED_LOCK:
        _prune_revoked(now_ts)
        _REVOKED_TOKENS[jti] = exp
    try:
        revoke_jti(jti, exp, now_ts)
    except Exception as exc:
        logger.warning("Failed to persist revoked jti=%s to DB: %s", jti, exc)
    return True


def decode_token(value: str) -> dict:
    try:
        body, sig = value.split('.', 1)
        expected = _b64(hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            raise ValueError
        payload = json.loads(_unb64(body))
        now_ts = int(datetime.now(timezone.utc).timestamp())
        if payload.get('exp', 0) < now_ts:
            raise ValueError
        jti = payload.get('jti')
        if jti:
            with _REVOKED_LOCK:
                if jti in _REVOKED_TOKENS:
                    raise ValueError
            try:
                if is_jti_revoked(jti):
                    raise ValueError
            except ValueError:
                raise
            except Exception as exc:
                logger.error("Token revocation check error (fail-closed) for jti=%s: %s", jti, exc)
                raise ValueError("Token revocation check unavailable")
        return payload
    except Exception:
        raise HTTPException(401, 'Invalid or expired token')
