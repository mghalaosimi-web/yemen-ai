"""Shared test isolation for external AI providers.

Legacy API and memory tests exercise application behavior, not third-party billing or
network availability. Dedicated tests in test_ai_modes.py cover the real provider
request construction and mode fan-out with controlled HTTP responses.
"""
import pytest


@pytest.fixture(autouse=True)
def isolate_chat_provider_calls(monkeypatch, request):
    if request.node.path.name == "test_ai_modes.py":
        return

    from backend.ai.provider import StrictModelProvider

    def deterministic_test_response(self, prompt, system=""):
        return "Test AI response"

    monkeypatch.setattr(StrictModelProvider, "generate", deterministic_test_response)
