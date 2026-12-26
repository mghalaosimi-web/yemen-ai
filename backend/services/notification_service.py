from __future__ import annotations

import asyncio
import json
import threading
import uuid
from typing import Any

from app.data.database import connect, initialize_database

VALID_LEVELS = ('info', 'success', 'warning', 'error')


def _put_nonblocking(queue: asyncio.Queue, item: dict[str, Any]) -> None:
    if queue.full():
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            pass
    try:
        queue.put_nowait(item)
    except asyncio.QueueFull:
        pass


class InternalEventBus:
    """Thread-safe, non-blocking in-process event bus for SSE and internal consumers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[str, tuple[asyncio.AbstractEventLoop | None, asyncio.Queue]] = {}

    def subscribe(self, max_queue_size: int = 100) -> tuple[str, asyncio.Queue]:
        sub_id = uuid.uuid4().hex
        try:
            loop: asyncio.AbstractEventLoop | None = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        queue: asyncio.Queue = asyncio.Queue(maxsize=max(1, max_queue_size))
        with self._lock:
            self._subscribers[sub_id] = (loop, queue)
        return sub_id, queue

    def unsubscribe(self, sub_id: str) -> None:
        with self._lock:
            self._subscribers.pop(sub_id, None)

    def subscriber_count(self) -> int:
        with self._lock:
            return len(self._subscribers)

    def publish(self, event: dict[str, Any]) -> int:
        with self._lock:
            targets = list(self._subscribers.items())
        if not targets:
            return 0
        try:
            current_loop: asyncio.AbstractEventLoop | None = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        delivered = 0
        for _, (loop, queue) in targets:
            try:
                if loop is not None and not loop.is_closed() and loop is not current_loop:
                    loop.call_soon_threadsafe(_put_nonblocking, queue, event)
                else:
                    _put_nonblocking(queue, event)
                delivered += 1
            except Exception:
                # Non-blocking guarantee: never fail publisher on a stale/broken subscriber.
                continue
        return delivered


class NotificationService:
    """Role- and owner-scoped notification & preference manager."""

    def __init__(self, event_bus: InternalEventBus | None = None) -> None:
        self.event_bus = event_bus or InternalEventBus()

    @staticmethod
    def _row_to_dict(row: Any) -> dict[str, Any]:
        d = dict(row)
        try:
            d['metadata'] = json.loads(d.pop('metadata_json', '{}') or '{}')
        except Exception:
            d['metadata'] = {}
        d['is_read'] = bool(d.get('is_read', 0))
        return d

    @staticmethod
    def matches_scope(notification: dict[str, Any], username: str, role: str) -> bool:
        owner = str(notification.get('owner_username') or '')
        target_role = str(notification.get('target_role') or '')
        if owner:
            return owner == username
        return target_role == role or target_role == 'all'

    def publish(self, notification: dict[str, Any]) -> int:
        try:
            return self.event_bus.publish({'type': 'notification', 'data': notification})
        except Exception:
            return 0

    def create(
        self,
        title: str,
        message: str = '',
        *,
        owner_username: str = '',
        target_role: str = '',
        category: str = 'system',
        level: str = 'info',
        metadata: dict[str, Any] | None = None,
        publish: bool = True,
    ) -> dict[str, Any]:
        initialize_database()
        clean_level = level if level in VALID_LEVELS else 'info'
        clean_category = (category or 'system').strip()[:64] or 'system'
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        with connect() as c:
            cur = c.execute(
                '''
                INSERT INTO notifications(
                    owner_username, target_role, category, level, title, message, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    (owner_username or '').strip(),
                    (target_role or '').strip(),
                    clean_category,
                    clean_level,
                    title.strip()[:250],
                    (message or '').strip()[:2000],
                    meta_json,
                ),
            )
            row = c.execute('SELECT * FROM notifications WHERE id = ?', (cur.lastrowid,)).fetchone()
        notif = self._row_to_dict(row)
        if publish:
            self.publish(notif)
        return notif

    def list(
        self,
        username: str,
        role: str,
        *,
        unread_only: bool = False,
        category: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        initialize_database()
        safe_limit = max(1, min(int(limit), 200))
        safe_offset = max(0, int(offset))
        clean_category = category.strip() if category else None
        with connect() as c:
            rows = c.execute(
                '''
                SELECT * FROM notifications
                WHERE (owner_username = ? OR (owner_username = '' AND (target_role = ? OR target_role = 'all')))
                  AND (? = 0 OR is_read = 0)
                  AND (? IS NULL OR category = ?)
                ORDER BY id DESC
                LIMIT ? OFFSET ?
                ''',
                (
                    username,
                    role,
                    1 if unread_only else 0,
                    clean_category,
                    clean_category,
                    safe_limit,
                    safe_offset,
                ),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def unread_count(self, username: str, role: str) -> int:
        initialize_database()
        with connect() as c:
            row = c.execute(
                '''
                SELECT COUNT(*) AS n
                FROM notifications
                WHERE (owner_username = ? OR (owner_username = '' AND (target_role = ? OR target_role = 'all')))
                  AND is_read = 0
                ''',
                (username, role),
            ).fetchone()
        return int(row['n']) if row else 0

    def mark_read(self, notif_id: int, username: str, role: str) -> bool:
        initialize_database()
        with connect() as c:
            cur = c.execute(
                '''
                UPDATE notifications
                SET is_read = 1, read_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND (owner_username = ? OR (owner_username = '' AND (target_role = ? OR target_role = 'all')))
                ''',
                (int(notif_id), username, role),
            )
            return cur.rowcount > 0

    def mark_all_read(self, username: str, role: str) -> int:
        initialize_database()
        with connect() as c:
            cur = c.execute(
                '''
                UPDATE notifications
                SET is_read = 1, read_at = CURRENT_TIMESTAMP
                WHERE is_read = 0
                  AND (owner_username = ? OR (owner_username = '' AND (target_role = ? OR target_role = 'all')))
                ''',
                (username, role),
            )
            return cur.rowcount

    def get_preferences(self, username: str) -> dict[str, Any]:
        initialize_database()
        with connect() as c:
            row = c.execute(
                'SELECT * FROM notification_preferences WHERE username = ?',
                (username,),
            ).fetchone()
        if not row:
            return {
                'username': username,
                'in_app_enabled': True,
                'sse_enabled': True,
                'email_enabled': False,
                'muted_categories': [],
                'min_level': 'info',
                'updated_at': '',
            }
        try:
            muted = json.loads(row['muted_categories_json'] or '[]')
            if not isinstance(muted, list):
                muted = []
        except Exception:
            muted = []
        return {
            'username': row['username'],
            'in_app_enabled': bool(row['in_app_enabled']),
            'sse_enabled': bool(row['sse_enabled']),
            'email_enabled': bool(row['email_enabled']),
            'muted_categories': muted,
            'min_level': row['min_level'] if row['min_level'] in VALID_LEVELS else 'info',
            'updated_at': row['updated_at'] or '',
        }

    def update_preferences(
        self,
        username: str,
        *,
        in_app_enabled: bool | None = None,
        sse_enabled: bool | None = None,
        email_enabled: bool | None = None,
        muted_categories: list[str] | None = None,
        min_level: str | None = None,
    ) -> dict[str, Any]:
        current = self.get_preferences(username)
        new_in_app = current['in_app_enabled'] if in_app_enabled is None else bool(in_app_enabled)
        new_sse = current['sse_enabled'] if sse_enabled is None else bool(sse_enabled)
        new_email = current['email_enabled'] if email_enabled is None else bool(email_enabled)
        new_muted = (
            current['muted_categories']
            if muted_categories is None
            else [str(c).strip() for c in muted_categories if str(c).strip()][:50]
        )
        new_level = (
            min_level if (min_level in VALID_LEVELS) else current['min_level']
        )
        with connect() as c:
            c.execute(
                '''
                INSERT INTO notification_preferences(
                    username, in_app_enabled, sse_enabled, email_enabled, muted_categories_json, min_level, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(username) DO UPDATE SET
                    in_app_enabled = excluded.in_app_enabled,
                    sse_enabled = excluded.sse_enabled,
                    email_enabled = excluded.email_enabled,
                    muted_categories_json = excluded.muted_categories_json,
                    min_level = excluded.min_level,
                    updated_at = CURRENT_TIMESTAMP
                ''',
                (
                    username,
                    int(new_in_app),
                    int(new_sse),
                    int(new_email),
                    json.dumps(new_muted, ensure_ascii=False),
                    new_level,
                ),
            )
        return self.get_preferences(username)


event_bus = InternalEventBus()
notification_service = NotificationService(event_bus=event_bus)
