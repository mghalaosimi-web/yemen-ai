from __future__ import annotations

from backend.services.automatic_tool_router import AutomaticToolRouter


def test_founder_identity_arabic_and_english_queries():
    router = AutomaticToolRouter()
    for prompt in (
        "من أنت؟",
        "من صممك؟",
        "من برمجك وطورك؟",
        "مين سواك؟",
        "أخبرني عن مشاريع محمد العصيمي",
        "شهادات محمد العصيمي",
    ):
        res = router.execute(prompt)
        assert res is not None, prompt
        assert res["tool"] == "founder_identity"
        assert "محمد غالب العصيمي" in res["answer"]
        assert "https://github.com/mghalaosimi-web" in res["answer"]
        assert "https://mghalaosimi-web.vercel.app/" in res["answer"]
        assert "JSNAD" in res["answer"]
        assert "DEBWAN LIVE" in res["answer"]

    en = router.execute("Who developed you?")
    assert en is not None
    assert en["tool"] == "founder_identity"
    assert "Mohammed Ghaleb Alaosimi" in en["answer"]
    assert "16 digital badges" in en["answer"]

    assert router.execute("كيف أتعلم لغة بايثون؟") is None
