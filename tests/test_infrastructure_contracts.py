from pathlib import Path


def test_docker_image_has_ocr_runtime_and_non_root_user():
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "tesseract-ocr-ara" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "USER yemenai" in dockerfile
    assert "chown -R yemenai:yemenai /app/data" in dockerfile


def test_sqlite_backup_script_documents_verify_command():
    script = Path("scripts/sqlite_backup.py").read_text(encoding="utf-8")
    assert "PRAGMA integrity_check" in script
    assert "SHA-256" in script
    assert "--verify" in script
