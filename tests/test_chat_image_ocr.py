from fastapi.testclient import TestClient
from PIL import Image
import pytesseract

from app.main import app
from app.services.auth_service import create_token
from app.api.routes import _validate_chat_document_upload
from backend.rag.ingest import read_document_pages


def test_image_ocr_returns_arabic_english_source_metadata(tmp_path, monkeypatch):
    image_path = tmp_path / "receipt.png"
    Image.new("RGB", (12, 12), color="white").save(image_path, format="PNG")
    monkeypatch.setattr(
        pytesseract,
        "image_to_string",
        lambda image, lang, timeout: "نص عربي English OCR",
    )

    pages = read_document_pages(str(image_path))
    assert len(pages) == 1
    assert pages[0][0] == 1
    assert pages[0][1] == "نص عربي English OCR"
    assert pages[0][2] == {"ocr": True, "language": "ara+eng"}


def test_authenticated_chat_upload_indexes_image_ocr_text(tmp_path, monkeypatch):
    image_path = tmp_path / "chat-image.png"
    Image.new("RGB", (12, 12), color="white").save(image_path, format="PNG")
    monkeypatch.setattr(
        pytesseract,
        "image_to_string",
        lambda image, lang, timeout: "Invoice total 1500 ريال",
    )

    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('image-ocr-user', 'user')}"}
    )
    with image_path.open("rb") as handle:
        response = client.post(
            "/api/chat/documents",
            files={"file": ("receipt.png", handle, "image/png")},
        )

    assert response.status_code == 200
    assert response.json()["filename"] == "receipt.png"
    assert response.json()["pages"] == 1
    assert response.json()["chunks"] >= 1


def test_image_upload_rejects_mismatched_extension_signature(tmp_path):
    path = tmp_path / "fake.png"
    path.write_bytes(b"not an image")

    try:
        _validate_chat_document_upload(path, ".png")
    except ValueError as exc:
        assert "signature" in str(exc).lower()
    else:
        raise AssertionError("Invalid image signatures must be rejected")


def test_chat_document_ingestion_runs_outside_event_loop_and_uses_worker_thread(tmp_path, monkeypatch):
    import asyncio

    import app.api.routes as routes
    from app.services.ai_service import ai_service

    monkeypatch.setattr(routes, "UPLOAD_DIR", tmp_path)

    def fake_ingest(path, metadata_base):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise AssertionError("CPU-heavy ingestion must not run on the event loop")
        assert metadata_base["owner"] == "worker-user"
        return {
            "chunks": 1,
            "items": [{"metadata": {"page": 1, "ocr": False}}],
        }

    monkeypatch.setattr(ai_service.intelligence, "ingest", fake_ingest)

    client = TestClient(app)
    client.headers.update(
        {"Authorization": f"Bearer {create_token('worker-user', 'user')}"}
    )
    response = client.post(
        "/api/chat/documents",
        files={"file": ("notes.txt", b"Bounded worker-pool ingestion test.", "text/plain")},
    )

    assert response.status_code == 200
    assert response.json()["chunks"] == 1
    assert response.json()["pages"] == 1


def test_chat_upload_rejects_declared_mime_mismatch(tmp_path):
    from PIL import Image

    path = tmp_path / "valid.png"
    Image.new("RGB", (8, 8), color="white").save(path, format="PNG")

    try:
        _validate_chat_document_upload(path, ".png", "application/pdf")
    except ValueError as exc:
        assert "MIME" in str(exc)
    else:
        raise AssertionError("A mismatched declared MIME type must be rejected")
