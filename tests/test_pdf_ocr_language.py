import sys
import types

from backend.rag.ingest import _ocr_pdf_page


def test_scanned_pdf_ocr_uses_tesseract_ara_language_code(monkeypatch):
    calls = {}

    class FakeImage:
        @staticmethod
        def frombytes(*args, **kwargs):
            return object()

    def image_to_string(image, lang):
        calls["language"] = lang
        if lang != "ara+eng":
            raise RuntimeError("Tesseract language data not found")
        return "اختبار عربي English OCR"

    pil = types.ModuleType("PIL")
    pil.Image = FakeImage
    pytesseract = types.ModuleType("pytesseract")
    pytesseract.image_to_string = image_to_string
    fitz = types.ModuleType("fitz")
    fitz.Matrix = lambda *args: object()

    monkeypatch.setitem(sys.modules, "PIL", pil)
    monkeypatch.setitem(sys.modules, "pytesseract", pytesseract)
    monkeypatch.setitem(sys.modules, "fitz", fitz)

    class FakePage:
        def get_pixmap(self, **kwargs):
            return types.SimpleNamespace(width=1, height=1, samples=b"\\x00\\x00\\x00")

    text, used_ocr = _ocr_pdf_page(FakePage(), 1)

    assert used_ocr is True
    assert calls["language"] == "ara+eng"
    assert text == "اختبار عربي English OCR"
