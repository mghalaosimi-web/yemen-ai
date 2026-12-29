from __future__ import annotations

from pathlib import Path

from backend.services.automatic_tool_router import AutomaticToolRouter


def test_founder_identity_arabic_and_english_queries():
    router = AutomaticToolRouter()
    for prompt in (
        "من أنت؟",
        "من انت",
        "من صممك؟",
        "من برمجك وطورك؟",
        "مين سواك؟",
        "ماذا تعرف عن محمد العصيمي",
        "محمد العصيمي",
        "من اللي صمم هذا التطبيق",
        "أخبرني عن مشاريع محمد العصيمي",
        "شهادات محمد العصيمي",
    ):
        res = router.execute(prompt)
        assert res is not None, prompt
        assert res["tool"] == "founder_identity"
        assert "محمد غالب العصيمي" in res["answer"]
        assert "https://github.com/mghalaosimi-web" in res["answer"]
        assert "https://mghalaosimi.pages.dev/" in res["answer"]
        assert "JSNAD" in res["answer"]
        assert "DEBWAN LIVE" in res["answer"]

    for en_prompt in ("Who developed you?", "M.GH.AL"):
        en = router.execute(en_prompt)
        assert en is not None, en_prompt
        assert en["tool"] == "founder_identity"
        assert "Mohammed Ghaleb Alaosimi" in en["answer"]
        assert "16 digital badges" in en["answer"]

    for unrelated in (
        "كيف أتعلم لغة بايثون؟",
        "حدثني عن تاريخ اليمن",
        "معلومات عن البرمجة",
    ):
        assert router.execute(unrelated) is None, unrelated


def test_orchestrator_routes_identity_before_llm():
    from backend.services.conversation_orchestrator import ConversationOrchestrator
    from backend.services.intelligence_service import IntelligenceService

    class ExplodingProvider:
        def generate(self, *_args, **_kwargs):
            raise AssertionError("LLM must not be called for deterministic founder_identity queries")

    svc = IntelligenceService()
    orch = ConversationOrchestrator()
    for prompt in ("من انت", "ماذا تعرف عن محمد العصيمي"):
        res = orch.process_turn(
            service=svc,
            provider_client=ExplodingProvider(),
            ai_mode="fast",
            message=prompt,
            session_id="test-identity-live",
        )
        assert res["status"] == "ok"
        assert "محمد غالب العصيمي" in res["answer"]
        assert "نيفيديا" not in res["answer"]
        assert "https://mghalaosimi.pages.dev/" in res["answer"]
        assert res["reasoning"]["routing"] == "automatic_tool_router"


def test_assistant_reply_card_and_collapsed_activity_badge():
    template = (Path(__file__).resolve().parents[1] / "reference" / "yemen-ai.html").read_text(encoding="utf-8")
    assert "msg-bubble-assistant" in template
    assert "const isOpen = Boolean(act.expanded) || act.status === 'failed';" in template

