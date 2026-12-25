from pathlib import Path

from backend.training.continuous_worker import ContinuousTrainingWorker


class _FakeService:
    def __init__(self):
        self.rag = type("Rag", (), {"store": type("Store", (), {"items": []})()})()
        self.ingested = []

    def ingest(self, path, metadata_base):
        self.ingested.append((path, metadata_base))
        self.rag.store.items.append({"path": path})


def test_default_worker_only_watches_repository_seed_knowledge():
    worker = ContinuousTrainingWorker(_FakeService())
    expected = Path(__file__).resolve().parents[1] / "knowledge_seed"
    assert worker.watch_dirs == [expected]
    assert all("uploads" not in str(path) for path in worker.watch_dirs)


def test_explicit_empty_watch_list_is_respected():
    worker = ContinuousTrainingWorker(_FakeService(), watch_dirs=[])
    assert worker.watch_dirs == []


def test_worker_does_not_follow_file_symlink_outside_watch_root(tmp_path):
    watched = tmp_path / "public"
    watched.mkdir()
    private_file = tmp_path / "private.txt"
    private_file.write_text("private course content", encoding="utf-8")
    (watched / "linked.txt").symlink_to(private_file)

    service = _FakeService()
    worker = ContinuousTrainingWorker(service, watch_dirs=[watched])
    result = worker.scan_once()

    assert result["files_indexed"] == 0
    assert service.ingested == []
    assert any("outside watch directory" in error for error in result["errors"])


def test_automatic_background_training_is_opt_in(monkeypatch):
    import backend.api.training as training_api

    started = []

    class FakeWorker:
        def start(self):
            started.append(True)

    monkeypatch.setattr(training_api, "_get_auto_worker", lambda: FakeWorker())
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("YEMEN_AI_AUTO_TRAIN", raising=False)

    training_api.ensure_auto_training_started()
    assert started == []

    monkeypatch.setenv("YEMEN_AI_AUTO_TRAIN", "true")
    training_api.ensure_auto_training_started()
    assert started == [True]
