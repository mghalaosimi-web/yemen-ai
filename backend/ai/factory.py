import os

from .provider import (
    AgentProvider,
    EchoProvider,
    GeminiProvider,
    HybridProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
    StrictModelProvider,
)


def _mode_model_providers():
    openrouter = StrictModelProvider(
        name="openrouter-free",
        display_name="OpenRouter Free",
        base_url="https://openrouter.ai/api/v1",
        api_key=os.getenv("OPENROUTER_API_KEY", ""),
        model="openrouter/free",
    )
    mistral_api_enabled = os.getenv("MISTRAL_API_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
    mistral = StrictModelProvider(
        name="mistral",
        display_name="Mistral",
        base_url=os.getenv("MISTRAL_BASE_URL", "https://api.mistral.ai/v1"),
        api_key=os.getenv("MISTRAL_API_KEY", ""),
        model=os.getenv("MISTRAL_MODEL", "mistral-small-latest"),
        enabled=mistral_api_enabled,
        unavailable_reason=(
            "" if mistral_api_enabled
            else "Mistral API access is disabled until a no-cost API entitlement is confirmed"
        ),
    )
    gemini = StrictModelProvider(
        name="gemini",
        display_name="Gemini",
        base_url=os.getenv(
            "GEMINI_API_BASE_URL",
            "https://generativelanguage.googleapis.com/v1beta/openai",
        ),
        api_key=os.getenv("GEMINI_API_KEY", ""),
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        enabled=True,
        unavailable_reason="",
    )
    return openrouter, mistral, gemini


def get_mode_provider(mode: str = "balanced"):
    """Return only the provider(s) explicitly assigned to a public chat mode."""
    selected = str(mode or "balanced").strip().lower()
    openrouter, mistral, gemini = _mode_model_providers()
    if selected == "fast":
        return openrouter
    if selected == "balanced":
        return mistral
    if selected == "deep":
        return gemini
    if selected == "agent":
        return AgentProvider(openrouter, mistral, gemini)
    raise ValueError("Unsupported AI mode")


def get_ai_provider(config=None):
    config = config or {}
    provider = str(config.get("provider") or os.getenv("AI_PROVIDER", "echo")).lower()
    if provider == "gemini":
        return GeminiProvider(base_url=config.get("base_url") or None, model=config.get("model") or None)
    if provider == "hybrid":
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        mistral_key = os.getenv("MISTRAL_API_KEY", "").strip()
        cloud_base_url = config.get("base_url") or os.getenv("AI_API_BASE_URL", "")
        cloud_key = os.getenv("AI_API_KEY", "").strip()

        openrouter_provider = (
            OpenAICompatibleProvider(
                base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
                api_key=openrouter_key,
                model=os.getenv("OPENROUTER_MODEL", "openrouter/free"),
            )
            if openrouter_key else None
        )
        mistral_provider = (
            OpenAICompatibleProvider(
                base_url=os.getenv("MISTRAL_BASE_URL", "https://api.mistral.ai/v1"),
                api_key=mistral_key,
                model=os.getenv("MISTRAL_MODEL", "mistral-small-latest"),
            )
            if mistral_key else None
        )
        custom_provider = (
            OpenAICompatibleProvider(
                base_url=cloud_base_url or None,
                api_key=cloud_key,
                model=config.get("model") or None,
            )
            if cloud_key else None
        )

        fallbacks = []
        if gemini_key and not config.get("base_url"):
            cfg_model = config.get("model") or None
            if cfg_model and "gemini" not in str(cfg_model).lower():
                cfg_model = None
            cloud_provider = GeminiProvider(model=cfg_model)
            fallbacks = [p for p in (openrouter_provider, mistral_provider, custom_provider) if p is not None]
        elif openrouter_key and not cloud_key and not config.get("base_url"):
            cloud_provider = openrouter_provider
            fallbacks = [p for p in (mistral_provider,) if p is not None]
        elif mistral_key and not cloud_key and not config.get("base_url"):
            cloud_provider = mistral_provider
        else:
            if "generativelanguage.googleapis.com" in str(cloud_base_url).lower():
                cloud_key = gemini_key or cloud_key
            cloud_provider = OpenAICompatibleProvider(
                base_url=cloud_base_url or None,
                api_key=cloud_key,
                model=config.get("model") or None,
            )
            fallbacks = [p for p in (openrouter_provider, mistral_provider) if p is not None]
        return HybridProvider(
            cloud_provider=cloud_provider,
            local_provider=OllamaProvider(),
            secondary_cloud_providers=fallbacks,
        )
    if provider == "ollama":
        return OllamaProvider(base_url=config.get("base_url") or None, model=config.get("model") or None)
    if provider in {"openai", "openai-compatible", "api"}:
        return OpenAICompatibleProvider(
            base_url=config.get("base_url") or None,
            api_key=os.getenv("AI_API_KEY", ""),
            model=config.get("model") or None,
        )
    return EchoProvider()
