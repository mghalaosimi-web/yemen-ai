"""Production signing-key validation regression tests."""
import pytest

from app.core.config import validate_runtime_secret


def test_production_rejects_development_placeholder():
    with pytest.raises(RuntimeError, match="must be set"):
        validate_runtime_secret("production", "development-only-change-me")


@pytest.mark.parametrize("secret", ["", "short", "x" * 31])
def test_production_rejects_short_signing_keys(secret):
    with pytest.raises(RuntimeError, match="at least 32 characters"):
        validate_runtime_secret("production", secret)


def test_production_rejects_low_diversity_signing_keys():
    with pytest.raises(RuntimeError, match="10 distinct characters"):
        validate_runtime_secret("production", "x" * 64)


def test_production_accepts_long_generated_signing_key():
    validate_runtime_secret("production", "a9F3d7K2m8P4q6R1v5X0z3B7n2M9c4T8")


def test_non_production_keeps_development_defaults_usable():
    validate_runtime_secret("development", "development-only-change-me")
