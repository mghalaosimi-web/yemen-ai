import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.routes import require
from app.data.database import add_activity, connect, initialize_database

router = APIRouter(prefix='/api/v1/developer', tags=['developer'])

VALID_SCOPES = {'read', 'write', 'chat', 'knowledge', 'training', 'admin'}


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    scopes: list[str] = Field(default_factory=lambda: ['read'], min_length=1, max_length=10)
    rate_limit_rpm: int = Field(default=60, ge=1, le=10000)
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)


def _hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode('utf-8')).hexdigest()


def verify_api_key(raw_key: str) -> dict[str, Any] | None:
    """Verify a raw API key using SHA-256 and constant-time hmac.compare_digest."""
    if not raw_key or not raw_key.startswith('yai_'):
        return None
    initialize_database()
    prefix = raw_key[:12]
    candidate_hash = _hash_api_key(raw_key)
    with connect() as c:
        rows = c.execute(
            '''
            SELECT id, name, key_hash, key_prefix, owner_username, scopes_json,
                   rate_limit_rpm, active, expires_at, revoked_at, last_used_at, created_at
            FROM api_keys
            WHERE key_prefix = ? AND active = 1
            ''',
            (prefix,),
        ).fetchall()
        matched: dict[str, Any] | None = None
        for row in rows:
            stored_hash = row['key_hash'] or ''
            if hmac.compare_digest(candidate_hash, stored_hash):
                matched = dict(row)
                break
        if not matched:
            return None
        if matched.get('revoked_at'):
            return None
        expires_at = matched.get('expires_at') or ''
        if expires_at:
            try:
                exp_dt = datetime.fromisoformat(expires_at)
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=UTC)
                if exp_dt <= datetime.now(UTC):
                    return None
            except ValueError:
                return None
        c.execute(
            'UPDATE api_keys SET last_used_at = CURRENT_TIMESTAMP WHERE id = ?',
            (matched['id'],),
        )
    try:
        matched['scopes'] = json.loads(matched.pop('scopes_json', '["read"]') or '["read"]')
    except Exception:
        matched['scopes'] = ['read']
    matched.pop('key_hash', None)
    matched['active'] = bool(matched.get('active', 0))
    return matched


def _serialize_key_row(row: Any) -> dict[str, Any]:
    d = dict(row)
    d.pop('key_hash', None)
    try:
        d['scopes'] = json.loads(d.pop('scopes_json', '["read"]') or '["read"]')
    except Exception:
        d['scopes'] = ['read']
    d['active'] = bool(d.get('active', 0))
    return d


@router.post('/keys')
def create_api_key(
    body: ApiKeyCreate,
    claims=Depends(require('admin', 'developer')),
):
    initialize_database()
    clean_scopes = [s.strip() for s in body.scopes if s.strip() in VALID_SCOPES]
    if not clean_scopes:
        raise HTTPException(400, 'At least one valid scope is required')
    if 'admin' in clean_scopes and claims.get('role') != 'admin':
        raise HTTPException(403, 'Only admin can issue admin-scoped API keys')

    raw_key = f'yai_{secrets.token_urlsafe(32)}'
    key_prefix = raw_key[:12]
    key_hash = _hash_api_key(raw_key)
    expires_at = ''
    if body.expires_in_days is not None:
        expires_at = (
            datetime.now(UTC) + timedelta(days=body.expires_in_days)
        ).isoformat()

    owner = claims['sub']
    with connect() as c:
        cur = c.execute(
            '''
            INSERT INTO api_keys(
                name, key_hash, key_prefix, owner_username, scopes_json,
                rate_limit_rpm, expires_at, active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            ''',
            (
                body.name.strip(),
                key_hash,
                key_prefix,
                owner,
                json.dumps(clean_scopes, ensure_ascii=False),
                int(body.rate_limit_rpm),
                expires_at,
            ),
        )
        row = c.execute(
            '''
            SELECT id, name, key_prefix, owner_username, scopes_json,
                   rate_limit_rpm, active, expires_at, revoked_at, last_used_at, created_at
            FROM api_keys WHERE id = ?
            ''',
            (cur.lastrowid,),
        ).fetchone()
    add_activity(claims['role'], 'api_key_created', f'{owner}:{key_prefix}')
    result = _serialize_key_row(row)
    result['api_key'] = raw_key
    return result


@router.get('/keys')
def list_api_keys(claims=Depends(require('admin', 'developer'))):
    initialize_database()
    with connect() as c:
        if claims.get('role') == 'admin':
            rows = c.execute(
                '''
                SELECT id, name, key_prefix, owner_username, scopes_json,
                       rate_limit_rpm, active, expires_at, revoked_at, last_used_at, created_at
                FROM api_keys
                ORDER BY id DESC
                '''
            ).fetchall()
        else:
            rows = c.execute(
                '''
                SELECT id, name, key_prefix, owner_username, scopes_json,
                       rate_limit_rpm, active, expires_at, revoked_at, last_used_at, created_at
                FROM api_keys
                WHERE owner_username = ?
                ORDER BY id DESC
                ''',
                (claims['sub'],),
            ).fetchall()
    return {'keys': [_serialize_key_row(r) for r in rows]}


@router.delete('/keys/{key_id}')
def revoke_api_key(
    key_id: int,
    claims=Depends(require('admin', 'developer')),
):
    initialize_database()
    with connect() as c:
        if claims.get('role') == 'admin':
            cur = c.execute(
                '''
                UPDATE api_keys
                SET active = 0, revoked_at = CURRENT_TIMESTAMP
                WHERE id = ? AND active = 1
                ''',
                (key_id,),
            )
        else:
            cur = c.execute(
                '''
                UPDATE api_keys
                SET active = 0, revoked_at = CURRENT_TIMESTAMP
                WHERE id = ? AND owner_username = ? AND active = 1
                ''',
                (key_id, claims['sub']),
            )
    if cur.rowcount == 0:
        raise HTTPException(404, 'API key not found or already revoked')
    add_activity(claims['role'], 'api_key_revoked', f'key_id={key_id}')
    return {'status': 'revoked', 'id': key_id}
