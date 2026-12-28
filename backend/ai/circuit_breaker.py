"""Small process-local circuit breaker for free-tier AI provider calls."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    if not value:
        return None
    try:
        return max(0.0, float(value.strip()))
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            current = now or datetime.now(timezone.utc)
            return max(0.0, (retry_at - current).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


class CircuitBreaker:
    """Thread-safe failure threshold/cooldown gate with a single half-open probe."""

    def __init__(self, failure_threshold: int = 3, reset_timeout: float = 60.0,
                 max_retry_after: float = 86400.0, clock=time.monotonic):
        self.failure_threshold = max(1, int(failure_threshold))
        self.reset_timeout = max(1.0, float(reset_timeout))
        self.max_retry_after = max(self.reset_timeout, float(max_retry_after))
        self._clock = clock
        self._lock = threading.Lock()
        self._failures = 0
        self._open_until = 0.0
        self._half_open_probe = False
        self._last_failure: str | None = None

    def allow_request(self) -> bool:
        with self._lock:
            if self._open_until <= 0:
                return True
            now = self._clock()
            if now < self._open_until:
                return False
            # After cooldown, allow exactly one request to test provider recovery.
            # Concurrent callers remain blocked until that probe succeeds or fails.
            if self._half_open_probe:
                return False
            self._half_open_probe = True
            return True

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._open_until = 0.0
            self._half_open_probe = False
            self._last_failure = None

    def record_failure(self, error: Exception, *, retry_after: str | None = None,
                       immediate: bool = False) -> None:
        with self._lock:
            was_half_open_probe = self._half_open_probe
            self._half_open_probe = False
            self._failures += 1
            self._last_failure = type(error).__name__
            if was_half_open_probe or immediate or self._failures >= self.failure_threshold:
                delay = parse_retry_after(retry_after)
                if delay is None or delay <= 0:
                    delay = self.reset_timeout
                self._open_until = self._clock() + min(delay, self.max_retry_after)

    def status(self) -> dict:
        with self._lock:
            remaining = max(0.0, self._open_until - self._clock())
            state = "open" if remaining > 0 else "half_open" if self._half_open_probe else "closed"
            return {
                "state": state,
                "failures": self._failures,
                "retry_after_seconds": round(remaining, 2),
                "last_failure": self._last_failure,
                "scope": "process_local",
            }
