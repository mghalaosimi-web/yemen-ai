import os
from .provider import EchoProvider, OllamaProvider, OpenAICompatibleProvider, GeminiProvider, HybridProvider

def get_ai_provider(config=None):
    config=config or {}
    provider=str(config.get('provider') or os.getenv('AI_PROVIDER','echo')).lower()
    if provider=='gemini':
        return GeminiProvider(base_url=config.get('base_url') or None, model=config.get('model') or None)
    if provider=='hybrid':
        gemini_key = os.getenv('GEMINI_API_KEY', '').strip()
        cloud_base_url = config.get('base_url') or os.getenv('AI_API_BASE_URL', '')
        cloud_key = os.getenv('AI_API_KEY', '')
        if gemini_key and not config.get('base_url'):
            cfg_model = config.get('model') or None
            if cfg_model and 'gemini' not in str(cfg_model).lower():
                cfg_model = None
            cloud_provider = GeminiProvider(model=cfg_model)
        else:
            if 'generativelanguage.googleapis.com' in str(cloud_base_url).lower():
                cloud_key = gemini_key or cloud_key
            cloud_provider = OpenAICompatibleProvider(
                base_url=cloud_base_url or None,
                api_key=cloud_key,
                model=config.get('model') or None,
            )
        return HybridProvider(
            cloud_provider=cloud_provider,
            local_provider=OllamaProvider(),
        )
    if provider=='ollama':
        return OllamaProvider(base_url=config.get('base_url') or None, model=config.get('model') or None)
    if provider in {'openai','openai-compatible','api'}:
        return OpenAICompatibleProvider(base_url=config.get('base_url') or None, api_key=os.getenv('AI_API_KEY',''), model=config.get('model') or None)
    return EchoProvider()
