from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import uuid
from fastapi import HTTPException
from app.core.config import COOKIE_SECURE, PERSISTENT_SESSION_MINUTES, SECRET_KEY, TOKEN_TTL_MINUTES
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


def password_hash_needs_upgrade(encoded: str) -> bool:
    """Return whether a stored password hash should be upgraded after successful verification."""
    if not isinstance(encoded, str) or not encoded.startswith('pbkdf2_sha256    """Verify a password against either per-user salted PBKDF2 or legacy v4 hashes."""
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


def session_ttl_minutes(role: str, auth_provider: str | None = None) -> int:
    if role == 'user':
        return PERSISTENT_SESSION_MINUTES
    if auth_provider == 'google':
        return max(TOKEN_TTL_MINUTES, 60 * 24 * 7)
    return TOKEN_TTL_MINUTES


def create_token(
    username: str,
    role: str,
    ttl_minutes: int | None = None,
    *,
    auth_provider: str | None = None,
    google_sub: str | None = None,
    email: str | None = None,
    display_name: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    ttl = max(1, int(ttl_minutes)) if ttl_minutes is not None else session_ttl_minutes(role, auth_provider)
    payload = {
        'sub': username,
        'role': role,
        'jti': uuid.uuid4().hex,
        'iat': int(now.timestamp()),
        'exp': int((now + timedelta(minutes=ttl)).timestamp()),
    }
    if auth_provider:
        payload['auth_provider'] = str(auth_provider).strip().lower()
    if auth_provider == 'google':
        if google_sub:
            payload['google_sub'] = str(google_sub).strip()
        if email:
            payload['email'] = str(email).strip().lower()
        if display_name:
            payload['display_name'] = str(display_name).strip()[:120]
    body = _b64(json.dumps(payload, separators=(',', ':')).encode())
    sig = _b64(hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest())
    return body + '.' + sig


def set_session_cookie(response, token: str, ttl_minutes: int) -> None:
    max_age = min(max(60, int(ttl_minutes) * 60), 60 * 60 * 24 * 365)
    response.set_cookie(
        'yemen_ai_token',
        token,
        path='/',
        httponly=True,
        samesite='lax',
        secure=COOKIE_SECURE,
        max_age=max_age,
    )


def should_refresh_token(claims: dict, target_ttl_minutes: int | None = None) -> bool:
    if claims.get('role') != 'user':
        return False
    ttl = max(1, int(target_ttl_minutes)) if target_ttl_minutes is not None else PERSISTENT_SESSION_MINUTES
    exp = int(claims.get('exp') or 0)
    now_ts = int(datetime.now(timezone.utc).timestamp())
    return exp > now_ts and (exp - now_ts) < (ttl * 60) // 2


def refresh_persistent_session_if_needed(response, claims: dict) -> str | None:
    if not should_refresh_token(claims):
        return None
    ttl = session_ttl_minutes(str(claims.get('role') or 'user'), claims.get('auth_provider'))
    new_token = create_token(
        str(claims['sub']),
        str(claims['role']),
        ttl_minutes=ttl,
        auth_provider=claims.get('auth_provider'),
        google_sub=claims.get('google_sub'),
        email=claims.get('email'),
        display_name=claims.get('display_name'),
    )
    set_session_cookie(response, new_token, ttl)
    return new_token


def resolve_live_user_claims(claims: dict) -> dict | None:
    """Validate claims against SQLite, safely restoring non-privileged Google users after ephemeral DB resets."""
    username = claims.get('sub')
    role = claims.get('role')
    if not isinstance(username, str) or not username or not isinstance(role, str) or not role:
        return None
    current_user = _db.get_user(username)
    if current_user:
        return claims if current_user.get('role') == role else None
    if claims.get('auth_provider') == 'google' and role == 'user':
        google_sub = str(claims.get('google_sub') or '').strip()
        email = str(claims.get('email') or '').strip().lower()
        if google_sub and email and email == username.strip().lower():
            if _db.is_account_deleted(username, google_sub):
                return None
            restored = _db.get_or_create_google_user(
                google_sub=google_sub,
                email=email,
                name=str(claims.get('display_name') or '').strip(),
                password_hash_fn=lambda: hash_password(secrets.token_urlsafe(32)),
            )
            if restored and restored.get('role') == 'user':
                return claims
    return None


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
):
        return True
    try:
        algorithm, iterations, salt_hex, digest_hex = encoded.split('    """Verify a password against either per-user salted PBKDF2 or legacy v4 hashes."""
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


def session_ttl_minutes(role: str, auth_provider: str | None = None) -> int:
    if role == 'user':
        return PERSISTENT_SESSION_MINUTES
    if auth_provider == 'google':
        return max(TOKEN_TTL_MINUTES, 60 * 24 * 7)
    return TOKEN_TTL_MINUTES


def create_token(
    username: str,
    role: str,
    ttl_minutes: int | None = None,
    *,
    auth_provider: str | None = None,
    google_sub: str | None = None,
    email: str | None = None,
    display_name: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    ttl = max(1, int(ttl_minutes)) if ttl_minutes is not None else session_ttl_minutes(role, auth_provider)
    payload = {
        'sub': username,
        'role': role,
        'jti': uuid.uuid4().hex,
        'iat': int(now.timestamp()),
        'exp': int((now + timedelta(minutes=ttl)).timestamp()),
    }
    if auth_provider:
        payload['auth_provider'] = str(auth_provider).strip().lower()
    if auth_provider == 'google':
        if google_sub:
            payload['google_sub'] = str(google_sub).strip()
        if email:
            payload['email'] = str(email).strip().lower()
        if display_name:
            payload['display_name'] = str(display_name).strip()[:120]
    body = _b64(json.dumps(payload, separators=(',', ':')).encode())
    sig = _b64(hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest())
    return body + '.' + sig


def set_session_cookie(response, token: str, ttl_minutes: int) -> None:
    max_age = min(max(60, int(ttl_minutes) * 60), 60 * 60 * 24 * 365)
    response.set_cookie(
        'yemen_ai_token',
        token,
        path='/',
        httponly=True,
        samesite='lax',
        secure=COOKIE_SECURE,
        max_age=max_age,
    )


def should_refresh_token(claims: dict, target_ttl_minutes: int | None = None) -> bool:
    if claims.get('role') != 'user':
        return False
    ttl = max(1, int(target_ttl_minutes)) if target_ttl_minutes is not None else PERSISTENT_SESSION_MINUTES
    exp = int(claims.get('exp') or 0)
    now_ts = int(datetime.now(timezone.utc).timestamp())
    return exp > now_ts and (exp - now_ts) < (ttl * 60) // 2


def refresh_persistent_session_if_needed(response, claims: dict) -> str | None:
    if not should_refresh_token(claims):
        return None
    ttl = session_ttl_minutes(str(claims.get('role') or 'user'), claims.get('auth_provider'))
    new_token = create_token(
        str(claims['sub']),
        str(claims['role']),
        ttl_minutes=ttl,
        auth_provider=claims.get('auth_provider'),
        google_sub=claims.get('google_sub'),
        email=claims.get('email'),
        display_name=claims.get('display_name'),
    )
    set_session_cookie(response, new_token, ttl)
    return new_token


def resolve_live_user_claims(claims: dict) -> dict | None:
    """Validate claims against SQLite, safely restoring non-privileged Google users after ephemeral DB resets."""
    username = claims.get('sub')
    role = claims.get('role')
    if not isinstance(username, str) or not username or not isinstance(role, str) or not role:
        return None
    current_user = _db.get_user(username)
    if current_user:
        return claims if current_user.get('role') == role else None
    if claims.get('auth_provider') == 'google' and role == 'user':
        google_sub = str(claims.get('google_sub') or '').strip()
        email = str(claims.get('email') or '').strip().lower()
        if google_sub and email and email == username.strip().lower():
            if _db.is_account_deleted(username, google_sub):
                return None
            restored = _db.get_or_create_google_user(
                google_sub=google_sub,
                email=email,
                name=str(claims.get('display_name') or '').strip(),
                password_hash_fn=lambda: hash_password(secrets.token_urlsafe(32)),
            )
            if restored and restored.get('role') == 'user':
                return claims
    return None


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
, 3)
        return (
            algorithm != 'pbkdf2_sha256'
            or int(iterations) < _PBKDF2_ITERS
            or len(bytes.fromhex(salt_hex)) != 16
            or len(digest_hex) != 64
        )
    except (TypeError, ValueError):
        return True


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


def session_ttl_minutes(role: str, auth_provider: str | None = None) -> int:
    if role == 'user':
        return PERSISTENT_SESSION_MINUTES
    if auth_provider == 'google':
        return max(TOKEN_TTL_MINUTES, 60 * 24 * 7)
    return TOKEN_TTL_MINUTES


def create_token(
    username: str,
    role: str,
    ttl_minutes: int | None = None,
    *,
    auth_provider: str | None = None,
    google_sub: str | None = None,
    email: str | None = None,
    display_name: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    ttl = max(1, int(ttl_minutes)) if ttl_minutes is not None else session_ttl_minutes(role, auth_provider)
    payload = {
        'sub': username,
        'role': role,
        'jti': uuid.uuid4().hex,
        'iat': int(now.timestamp()),
        'exp': int((now + timedelta(minutes=ttl)).timestamp()),
    }
    if auth_provider:
        payload['auth_provider'] = str(auth_provider).strip().lower()
    if auth_provider == 'google':
        if google_sub:
            payload['google_sub'] = str(google_sub).strip()
        if email:
            payload['email'] = str(email).strip().lower()
        if display_name:
            payload['display_name'] = str(display_name).strip()[:120]
    body = _b64(json.dumps(payload, separators=(',', ':')).encode())
    sig = _b64(hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest())
    return body + '.' + sig


def set_session_cookie(response, token: str, ttl_minutes: int) -> None:
    max_age = min(max(60, int(ttl_minutes) * 60), 60 * 60 * 24 * 365)
    response.set_cookie(
        'yemen_ai_token',
        token,
        path='/',
        httponly=True,
        samesite='lax',
        secure=COOKIE_SECURE,
        max_age=max_age,
    )


def should_refresh_token(claims: dict, target_ttl_minutes: int | None = None) -> bool:
    if claims.get('role') != 'user':
        return False
    ttl = max(1, int(target_ttl_minutes)) if target_ttl_minutes is not None else PERSISTENT_SESSION_MINUTES
    exp = int(claims.get('exp') or 0)
    now_ts = int(datetime.now(timezone.utc).timestamp())
    return exp > now_ts and (exp - now_ts) < (ttl * 60) // 2


def refresh_persistent_session_if_needed(response, claims: dict) -> str | None:
    if not should_refresh_token(claims):
        return None
    ttl = session_ttl_minutes(str(claims.get('role') or 'user'), claims.get('auth_provider'))
    new_token = create_token(
        str(claims['sub']),
        str(claims['role']),
        ttl_minutes=ttl,
        auth_provider=claims.get('auth_provider'),
        google_sub=claims.get('google_sub'),
        email=claims.get('email'),
        display_name=claims.get('display_name'),
    )
    set_session_cookie(response, new_token, ttl)
    return new_token


def resolve_live_user_claims(claims: dict) -> dict | None:
    """Validate claims against SQLite, safely restoring non-privileged Google users after ephemeral DB resets."""
    username = claims.get('sub')
    role = claims.get('role')
    if not isinstance(username, str) or not username or not isinstance(role, str) or not role:
        return None
    current_user = _db.get_user(username)
    if current_user:
        return claims if current_user.get('role') == role else None
    if claims.get('auth_provider') == 'google' and role == 'user':
        google_sub = str(claims.get('google_sub') or '').strip()
        email = str(claims.get('email') or '').strip().lower()
        if google_sub and email and email == username.strip().lower():
            if _db.is_account_deleted(username, google_sub):
                return None
            restored = _db.get_or_create_google_user(
                google_sub=google_sub,
                email=email,
                name=str(claims.get('display_name') or '').strip(),
                password_hash_fn=lambda: hash_password(secrets.token_urlsafe(32)),
            )
            if restored and restored.get('role') == 'user':
                return claims
    return None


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
