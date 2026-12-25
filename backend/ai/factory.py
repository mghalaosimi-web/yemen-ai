import os
from .provider import EchoProvider, OllamaProvider, OpenAICompatibleProvider, GeminiProvider, HybridProvider

def get_ai_provider(config=None):
    config=config or {}
    provider=str(config.get('provider') or os.getenv('AI_PROVIDER','echo')).lower()
    if provider=='gemini':
        return GeminiProvider(base_url=config.get('base_url') or None, model=config.get('model') or None)
    if provider=='hybrid':
        return HybridProvider(
            cloud_provider=OpenAICompatibleProvider(base_url=config.get('base_url') or None, api_key=os.getenv('AI_API_KEY',''), model=config.get('model') or None),
            local_provider=OllamaProvider(),
        )
    if provider=='ollama':
        return OllamaProvider(base_url=config.get('base_url') or None, model=config.get('model') or None)
    if provider in {'openai','openai-compatible','api'}:
        return OpenAICompatibleProvider(base_url=config.get('base_url') or None, api_key=os.getenv('AI_API_KEY',''), model=config.get('model') or None)
    return EchoProvider()
