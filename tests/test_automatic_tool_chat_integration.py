import os
from unittest.mock import patch
import pytest
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.ai_service import ai_service
from app.services.auth_service import create_token


def test_chat_automatically_executes_local_analysis_for_inline_markdown_table():
    if os.getenv('YEMEN_AI_LIVE_EXTERNAL_TESTS') != '1':
        pytest.skip('This legacy test requires LocalToolRuntime, which is intentionally excluded from external-first chat responses.')
    client = TestClient(app)
    username = f"automatic-tool-{uuid4().hex[:12]}"
    token = create_token(username, "user")
    message = """حلل الجدول واحسب متوسط المبيعات:
| الصنف | المبيعات |
| --- | ---: |
| أ | ٢ |
| ب | ٤ |
"""
    intelligence = ai_service.intelligence
    with (
        patch.object(
            intelligence.orchestrator.router,
            "execute_retrieval",
            side_effect=AssertionError("explicit local table analysis must skip knowledge retrieval"),
        ),
        patch.object(
            intelligence.brain,
            "answer",
            side_effect=AssertionError("explicit local table analysis must not invoke the general answer engine"),
        ),
    ):
        response = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": message, "session_id": uuid4().hex},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "LocalToolRuntime"
    assert payload["reasoning"]["automatic_tool_execution"]["executed"] is True
    assert payload["reasoning"]["automatic_tool_execution"]["tool"] == "tabular_analysis"
    assert payload["reasoning"]["automatic_tool_execution"]["input_rows"] == 2
    assert "المتوسط 3" in payload["reply"]
    assert any(
        source.get("source") == "automatic_tool_runtime"
        for source in payload["sources"]
    )
