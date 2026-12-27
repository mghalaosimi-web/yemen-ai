import ipaddress
import os
import socket
import time
from typing import Optional
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.api.routes import require
from app.data.database import set_setting, get_setting, add_activity, add_system_event
from app.services.intelligence_provider import get_intelligence
from backend.ai.factory import get_ai_provider

router = APIRouter(prefix='/api/models', tags=['model-control'])

_BLOCKED_HOSTS = {'metadata.google.internal', 'metadata', ipaddress.IPv4Address(0).compressed}


def _check_resolved_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, provider: str, allow_local: bool) -> None:
    if provider == 'ollama' and ip.is_loopback:
        return
    if ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        if not allow_local:
            raise HTTPException(400, 'Blocked link-local, multicast, reserved, or unspecified IP in base_url')
    if ip.is_private or ip.is_loopback:
        if not allow_local:
            raise HTTPException(400, 'Private or loopback base_url is blocked unless YEMEN_AI_ALLOW_LOCAL_OPENAI=true')


def _validate_provider_url(provider: str, base_url: str) -> str:
    url = base_url.strip()
    if not url:
        return ''
    parsed = urlparse(url)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
        raise HTTPException(400, 'base_url must be a valid http or https URL')
    host = parsed.hostname.lower()
    if host in _BLOCKED_HOSTS:
        raise HTTPException(400, 'Blocked internal metadata host in base_url')

    allow_local = os.getenv('YEMEN_AI_ALLOW_LOCAL_OPENAI', '').lower() == 'true'
    try:
        ip = ipaddress.ip_address(host)
        _check_resolved_ip(ip, provider, allow_local)
    except ValueError:
        if host == 'localhost' and provider != 'ollama' and not allow_local:
            raise HTTPException(400, 'Localhost base_url is blocked unless YEMEN_AI_ALLOW_LOCAL_OPENAI=true')
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        try:
            addr_infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            for entry in addr_infos:
                raw_ip = str(entry[4][0]).split('%', 1)[0]
                resolved_ip = ipaddress.ip_address(raw_ip)
                _check_resolved_ip(resolved_ip, provider, allow_local)
        except socket.gaierror:
            pass
    return url


class ProviderConfig(BaseModel):
    provider: str = Field(pattern='^(echo|ollama|openai-compatible|hybrid|gemini)$')
    model: str = Field(default='', max_length=200)
    base_url: str = Field(default='', max_length=500)


@router.get('/config')
def config(claims=Depends(require('admin', 'developer'))):
    return {'config': get_setting('ai_provider_config', {}), 'runtime': get_intelligence().health()}


@router.put('/config')
def update_config(body: ProviderConfig, claims=Depends(require('admin'))):
    data = body.model_dump()
    if body.provider == 'gemini' and not data['base_url']:
        data['base_url'] = 'https://generativelanguage.googleapis.com/v1beta/openai/'
    if body.provider == 'gemini' and not data['model']:
        raise HTTPException(400, 'model is required for Gemini')
    if body.provider == 'ollama' and not data['model']:
        data['model'] = 'llama3.2'
    if body.provider == 'ollama' and not data['base_url']:
        data['base_url'] = 'http://127.0.0.1:11434'
    if body.provider == 'openai-compatible' and (not data['model'] or not data['base_url']):
        raise HTTPException(400, 'model and base_url are required for openai-compatible provider')
    if data['base_url']:
        data['base_url'] = _validate_provider_url(body.provider, data['base_url'])
    set_setting('ai_provider_config', data)
    runtime = get_intelligence().reload_provider(data)
    add_activity(claims['role'], 'ai_provider_updated', body.provider)
    add_system_event('info', 'ai_provider_updated', body.provider)
    return {'message': 'AI provider configuration applied', 'config': data, 'runtime': runtime}


@router.post('/reload')
def reload_runtime(claims=Depends(require('admin', 'developer'))):
    runtime = get_intelligence().reload_provider()
    return {'message': 'AI runtime reloaded', 'runtime': runtime}


@router.post('/test')
def test_provider(body: Optional[ProviderConfig] = None, claims=Depends(require('admin', 'developer'))):
    if body is not None:
        cfg = body.model_dump()
        if cfg.get('base_url'):
            cfg['base_url'] = _validate_provider_url(cfg['provider'], cfg['base_url'])
        provider_obj = get_ai_provider(cfg)
    else:
        cfg = get_setting('ai_provider_config', {}) or {}
        if cfg.get('base_url'):
            _validate_provider_url(cfg.get('provider', 'echo'), cfg['base_url'])
        provider_obj = get_intelligence().provider

    st = provider_obj.status()
    provider_name = st.get('provider', getattr(provider_obj, 'name', 'unknown'))
    t0 = time.perf_counter()

    if provider_name == 'echo':
        return {
            'ok': True,
            'provider': provider_name,
            'latency_ms': round((time.perf_counter() - t0) * 1000, 2),
            'detail': 'Local echo fallback is ready',
            'status': st,
        }

    if not st.get('configured', True):
        return {
            'ok': False,
            'provider': provider_name,
            'latency_ms': round((time.perf_counter() - t0) * 1000, 2),
            'error': 'Provider is not fully configured',
            'status': st,
        }

    try:
        reply = provider_obj.generate('Reply with OK.', system='Connectivity test.')
        return {
            'ok': bool(reply),
            'provider': provider_name,
            'latency_ms': round((time.perf_counter() - t0) * 1000, 2),
            'detail': str(reply)[:120],
            'status': provider_obj.status(),
        }
    except Exception as exc:
        return {
            'ok': False,
            'provider': provider_name,
            'latency_ms': round((time.perf_counter() - t0) * 1000, 2),
            'error': str(exc),
            'status': provider_obj.status(),
        }
