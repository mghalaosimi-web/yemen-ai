import pytest

from backend.ai.provider import _extract_openai_compatible_answer


def test_extracts_and_trims_valid_provider_text():
    payload = {
        "choices": [
            {"message": {"content": "  إجابة النموذج  "}}
        ]
    }

    assert _extract_openai_compatible_answer(payload) == "إجابة النموذج"


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"choices": []},
        {"choices": [None]},
        {"choices": [{}]},
        {"choices": [{"message": None}]},
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": ["not", "text"]}}]},
        {"choices": [{"message": {"content": "   "}}]},
    ],
)
def test_rejects_malformed_or_empty_provider_response(payload):
    with pytest.raises(RuntimeError):
        _extract_openai_compatible_answer(payload)
