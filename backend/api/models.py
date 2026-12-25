import ipaddress
import os
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.api.routes import require
from app.data.database import set_setting, get_setting, add_activity, add_system_event
from app.services.intelligence_provider import get_intelligence

router = APIRouter(prefix='/api/models', tags=['model-control'])

_BLOCKED_HOSTS = {'metadata.google.internal', 'metadata', '0.0.0.0', 'localhost', 'localhost.localdomain'}


def _validate_provider_url(provider: str, base_url: str) -> str:
    url = base_url.strip()
    if not url:
        return ''
    parsed = urlparse(url)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
        raise HTTPException(400, 'base_url must be a valid http or https URL')
    host = parsed.hostname.lower()
    allow_local_openai = os.getenv('YEMEN_AI_ALLOW_LOCAL_OPENAI', '').lower() == 'true'
    allow_local_host = provider == 'ollama' or (provider == 'openai-compatible' and allow_local_openai)
    if (host in _BLOCKED_HOSTS and not (allow_local_host and host in {'localhost', 'localhost.localdomain'})) or (provider != 'ollama' and (host.endswith('.localhost') or host.endswith('.local'))):
        raise HTTPException(400, 'Blocked internal metadata host in base_url')
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
            raise HTTPException(400, 'Blocked non-public IP in base_url')
        if provider != 'ollama' and not ip.is_global:
            if not (provider == 'openai-compatible' and allow_local_openai and ip.is_loopback):
                raise HTTPException(400, 'Private or loopback base_url is blocked for remote providers')
        if provider == 'openai-compatible' and ip.is_loopback and not allow_local_openai:
            raise HTTPException(400, 'Loopback base_url is blocked for openai-compatible provider')
    except ValueError:
        if provider == 'openai-compatible' and host in {'localhost', 'localhost.localdomain'} and os.getenv('YEMEN_AI_ALLOW_LOCAL_OPENAI', '').lower() != 'true':
            raise HTTPException(400, 'Localhost base_url is blocked for openai-compatible provider')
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
