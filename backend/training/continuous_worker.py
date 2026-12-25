from __future__ import annotations
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

SUPPORTED_EXTS = {'.txt', '.md', '.json', '.csv', '.pdf', '.docx'}


class ContinuousTrainingWorker:
    """Watches knowledge directories and continuously indexes new/updated files into RAG + Graph."""

    def __init__(self, intelligence_service, watch_dirs: List[Path] | None = None, interval_seconds: int = 300):
        self.service = intelligence_service
        root = Path(__file__).resolve().parents[2]
        self.watch_dirs = list(watch_dirs) if watch_dirs is not None else [root / 'knowledge_seed']
        self.interval_seconds = max(10, int(interval_seconds))
        self._lock = threading.Lock()
        self._seen_mtimes: Dict[str, float] = {}
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.last_run: str | None = None
        self.total_scans: int = 0
        self.total_files_indexed: int = 0
        self.total_chunks_added: int = 0

    def scan_once(self) -> Dict[str, Any]:
        with self._lock:
            files_indexed = 0
            chunks_added = 0
            errors: List[str] = []
            for d in self.watch_dirs:
                if not d.exists():
                    continue
                try:
                    watch_root = d.resolve(strict=True)
                except OSError as exc:
                    errors.append(f'{d.name}: {str(exc)[:120]}')
                    continue
                for p in sorted(d.rglob('*')):
                    try:
                        if not p.is_file() or p.suffix.lower() not in SUPPORTED_EXTS:
                            continue
                        resolved = p.resolve(strict=True)
                        # Do not follow file symlinks outside the explicitly watched tree.
                        if not resolved.is_relative_to(watch_root):
                            errors.append(f'{p.name}: skipped path outside watch directory')
                            continue
                        key = str(resolved)
                        mtime = resolved.stat().st_mtime
                        if self._seen_mtimes.get(key) == mtime:
                            continue
                        before = len(self.service.rag.store.items)
                        self.service.ingest(
                            str(p),
                            metadata_base={
                                'source': p.name,
                                'owner_scope': 'public',
                                'training_artifact': 'continuous_auto_train',
                            },
                        )
                        after = len(self.service.rag.store.items)
                        delta = max(0, after - before)
                        chunks_added += delta
                        files_indexed += 1
                        self._seen_mtimes[key] = mtime
                    except Exception as exc:
                        errors.append(f'{p.name}: {str(exc)[:120]}')
            self.total_scans += 1
            self.total_files_indexed += files_indexed
            self.total_chunks_added += chunks_added
            self.last_run = datetime.now(timezone.utc).isoformat()
            return {
                'status': 'completed',
                'files_indexed': files_indexed,
                'chunks_added': chunks_added,
                'errors': errors,
                'last_run': self.last_run,
            }

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()

        def _loop():
            while not self._stop_event.is_set():
                try:
                    self.scan_once()
                except Exception:
                    pass
                self._stop_event.wait(self.interval_seconds)

        self._thread = threading.Thread(target=_loop, name='yemen-ai-auto-trainer', daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def status(self) -> Dict[str, Any]:
        return {
            'running': bool(self._thread and self._thread.is_alive()),
            'interval_seconds': self.interval_seconds,
            'watch_dirs': [str(d) for d in self.watch_dirs],
            'total_scans': self.total_scans,
            'total_files_indexed': self.total_files_indexed,
            'total_chunks_added': self.total_chunks_added,
            'last_run': self.last_run,
        }
