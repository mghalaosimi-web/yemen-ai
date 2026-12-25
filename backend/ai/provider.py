from __future__ import annotations
from abc import ABC, abstractmethod
import os, urllib.request, urllib.error, json
from backend.ai.circuit_breaker import CircuitBreaker

class AIProvider(ABC):
    name = 'unknown'
    @abstractmethod
    def generate(self, prompt: str, system: str = '') -> str: raise NotImplementedError
    def status(self) -> dict: return {'provider': self.name, 'configured': True, 'mode': 'unknown'}

class EchoProvider(AIProvider):
    name='echo'
    def generate(self, prompt: str, system: str = '') -> str:
        return 'Yemen AI (local fallback): ' + prompt
    def status(self): return {'provider':self.name,'configured':True,'mode':'local_fallback','note':'No external AI model is connected'}

class OllamaProvider(AIProvider):
    name='ollama'
    def __init__(self, base_url=None, model=None):
        self.base_url=(base_url or os.getenv('OLLAMA_BASE_URL','http://127.0.0.1:11434')).rstrip('/')
        self.model=model or os.getenv('OLLAMA_MODEL','llama3.2')
    def generate(self,prompt:str,system:str='')->str:
        payload=json.dumps({'model':self.model,'prompt':prompt,'system':system,'stream':False}).encode('utf-8')
        req=urllib.request.Request(self.base_url+'/api/generate',data=payload,headers={'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(req,timeout=120) as r:data=json.loads(r.read().decode('utf-8'))
        answer=data.get('response','').strip()
        if not answer: raise RuntimeError('Ollama returned an empty response')
        return answer
    def status(self): return {'provider':self.name,'configured':bool(self.model),'mode':'local_model','model':self.model,'base_url':self.base_url}

class OpenAICompatibleProvider(AIProvider):
    name='openai-compatible'
    def __init__(self,base_url=None,api_key=None,model=None):
        self.base_url=(base_url or os.getenv('AI_API_BASE_URL','')).rstrip('/')
        self.api_key=api_key or os.getenv('AI_API_KEY','')
        self.model=model or os.getenv('AI_MODEL','')
    def generate(self,prompt:str,system:str='')->str:
        if not self.base_url or not self.model: raise RuntimeError('AI_API_BASE_URL and AI_MODEL are required')
        payload=json.dumps({'model':self.model,'messages':[{'role':'system','content':system or 'You are Yemen AI.'},{'role':'user','content':prompt}],'temperature':0.4}).encode('utf-8')
        headers={'Content-Type':'application/json'}
        if self.api_key: headers['Authorization']='Bearer '+self.api_key
        endpoint = (
            self.base_url
            if self.base_url.endswith('/chat/completions')
            else (
                self.base_url + '/chat/completions'
                if self.base_url.endswith(('/v1', '/openai'))
                else self.base_url + '/v1/chat/completions'
            )
        )
        req=urllib.request.Request(endpoint,data=payload,headers=headers,method='POST')
        with urllib.request.urlopen(req,timeout=120) as r:data=json.loads(r.read().decode('utf-8'))
        answer=data['choices'][0]['message']['content'].strip()
        if not answer: raise RuntimeError('AI provider returned an empty response')
        return answer
    def status(self): return {'provider':self.name,'configured':bool(self.base_url and self.model),'mode':'remote_api','model':self.model,'base_url':self.base_url or None,'api_key_configured':bool(self.api_key)}


class GeminiProvider(OpenAICompatibleProvider):
    """Google Gemini through its official OpenAI-compatible endpoint."""
    name = 'gemini'

    def __init__(self, base_url=None, api_key=None, model=None):
        super().__init__(
            base_url=base_url or os.getenv('GEMINI_API_BASE_URL', 'https://generativelanguage.googleapis.com/v1beta/openai/'),
            api_key=api_key or os.getenv('GEMINI_API_KEY') or os.getenv('AI_API_KEY', ''),
            model=model or os.getenv('GEMINI_MODEL') or os.getenv('AI_MODEL', ''),
        )

    def generate_primary(self, prompt: str, system: str = '') -> str:
        if not self.status().get('configured'):
            raise RuntimeError('Gemini base URL and model are required')
        return self.generate(prompt, system=system)


class HybridProvider(AIProvider):
    name = 'hybrid'

    def __init__(self, cloud_provider=None, local_provider=None):
        self.cloud = cloud_provider or OpenAICompatibleProvider()
        self.local = local_provider or OllamaProvider()
        self.fallback = EchoProvider()
        self.cloud_circuit = CircuitBreaker(failure_threshold=3, reset_timeout=60)

    def generate_primary(self, prompt, system=''):
        """Call the configured cloud model without silently switching research directors."""
        if 'generativelanguage.googleapis.com' not in str(getattr(self.cloud, 'base_url', '')).lower():
            raise RuntimeError('Gemini primary endpoint is not configured; refusing to silently switch the research director')
        cloud_status = self.cloud.status()
        if not cloud_status.get('configured') or not cloud_status.get('api_key_configured'):
            raise RuntimeError('Gemini primary model or API key is not configured')
        if not self.cloud_circuit.allow_request():
            raise RuntimeError('Gemini provider circuit is open; retry after cooldown')
        try:
            answer = self.cloud.generate(prompt, system=system)
            self.cloud_circuit.record_success()
            return answer
        except Exception as exc:
            headers = getattr(exc, 'headers', None)
            retry_after = headers.get('Retry-After') if headers is not None else None
            self.cloud_circuit.record_failure(
                exc,
                retry_after=retry_after,
                immediate=getattr(exc, 'code', None) == 429 or getattr(exc, 'status_code', None) == 429,
            )
            raise

    def generate(self, prompt, system='', context=''):
        effective_prompt = f"{context}\n\n{prompt}" if context else prompt
        if self.cloud.status().get('configured') and self.cloud_circuit.allow_request():
            try:
                answer = self.cloud.generate(effective_prompt, system=system)
                self.cloud_circuit.record_success()
                return answer
            except Exception as exc:
                headers = getattr(exc, 'headers', None)
                retry_after = headers.get('Retry-After') if headers is not None else None
                self.cloud_circuit.record_failure(
                    exc,
                    retry_after=retry_after,
                    immediate=getattr(exc, 'code', None) == 429 or getattr(exc, 'status_code', None) == 429,
                )
        try:
            return self.local.generate(effective_prompt, system=system)
        except Exception:
            return self.fallback.generate(effective_prompt, system=system)

    def status(self):
        return {
            'provider': self.name,
            'configured': True,
            'mode': 'hybrid_cloud_local',
            'primary_role': 'Gemini' if 'generativelanguage.googleapis.com' in str(getattr(self.cloud, 'base_url', '')) else 'configured_cloud_model',
            'cloud': self.cloud.status(),
            'cloud_circuit': self.cloud_circuit.status(),
            'local': self.local.status(),
        }
