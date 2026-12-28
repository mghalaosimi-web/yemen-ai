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



@pytest.fixture(autouse=True)
def persist_test_token_subjects(monkeypatch, request):
    """Keep legacy API tests compatible with live-account JWT validation.

    Tests that mint a token directly must also have a corresponding account row.
    This wrapper creates only synthetic users in the disposable CI/test database;
    production token creation and authentication code are not changed.
    """
    from app.data import database
    from app.services import auth_service

    def create_test_token(original):
        def wrapped(username, role, *args, **kwargs):
            database.initialize_database()
            existing = database.get_user(username)
            if existing is None:
                database.create_user(username, "test-only-unusable-password-hash", role)
            return original(username, role, *args, **kwargs)
        return wrapped

    original_auth_create_token = auth_service.create_token
    monkeypatch.setattr(
        auth_service,
        "create_token",
        create_test_token(original_auth_create_token),
    )

    # Several older test modules imported create_token before fixtures execute.
    module = request.module
    module_create_token = getattr(module, "create_token", None)
    if callable(module_create_token):
        monkeypatch.setattr(
            module,
            "create_token",
            create_test_token(module_create_token),
        )
