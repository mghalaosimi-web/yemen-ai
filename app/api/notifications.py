import asyncio
import json
import time
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.routes import get_claims
from backend.services.notification_service import notification_service

router = APIRouter(prefix='/api/v1/notifications', tags=['notifications'])

HEARTBEAT_INTERVAL_SECONDS = 25.0
MAX_STREAM_ITERATIONS = 500
MAX_STREAM_SECONDS = 1800.0


class NotificationPreferencesUpdate(BaseModel):
    in_app_enabled: bool | None = None
    sse_enabled: bool | None = None
    email_enabled: bool | None = None
    muted_categories: list[str] | None = Field(default=None, max_length=50)
    min_level: str | None = Field(default=None, pattern='^(info|success|warning|error)$')


@router.get('')
def list_notifications(
    unread_only: bool = False,
    category: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    claims=Depends(get_claims),
):
    username = claims['sub']
    role = claims['role']
    items = notification_service.list(
        username,
        role,
        unread_only=unread_only,
        category=category,
        limit=limit,
        offset=offset,
    )
    unread = notification_service.unread_count(username, role)
    return {'items': items, 'unread_count': unread, 'count': len(items)}


@router.patch('/{notif_id}/read')
def mark_notification_read(notif_id: int, claims=Depends(get_claims)):
    updated = notification_service.mark_read(notif_id, claims['sub'], claims['role'])
    if not updated:
        raise HTTPException(404, 'Notification not found')
    return {'status': 'ok', 'id': notif_id, 'is_read': True}


@router.post('/read-all')
def mark_all_notifications_read(claims=Depends(get_claims)):
    updated = notification_service.mark_all_read(claims['sub'], claims['role'])
    return {'status': 'ok', 'updated': updated}


@router.get('/preferences')
def get_notification_preferences(claims=Depends(get_claims)):
    return notification_service.get_preferences(claims['sub'])


@router.put('/preferences')
def update_notification_preferences(
    body: NotificationPreferencesUpdate,
    claims=Depends(get_claims),
):
    return notification_service.update_preferences(
        claims['sub'],
        in_app_enabled=body.in_app_enabled,
        sse_enabled=body.sse_enabled,
        email_enabled=body.email_enabled,
        muted_categories=body.muted_categories,
        min_level=body.min_level,
    )


@router.get('/stream')
async def stream_notifications(
    request: Request,
    max_events: int = Query(default=100, ge=1, le=500),
    claims=Depends(get_claims),
):
    username = claims['sub']
    role = claims['role']
    prefs = notification_service.get_preferences(username)

    async def event_generator() -> AsyncIterator[str]:
        sub_id, queue = notification_service.event_bus.subscribe(max_queue_size=100)
        started_at = time.monotonic()
        iterations = 0
        delivered = 0
        try:
            init_payload = {
                'unread_count': notification_service.unread_count(username, role),
                'sse_enabled': prefs.get('sse_enabled', True),
            }
            yield f'event: connected\ndata: {json.dumps(init_payload, ensure_ascii=False)}\n\n'

            if not prefs.get('sse_enabled', True):
                return

            muted = set(prefs.get('muted_categories') or [])
            while iterations < MAX_STREAM_ITERATIONS and delivered < max_events:
                if (time.monotonic() - started_at) >= MAX_STREAM_SECONDS:
                    break
                if await request.is_disconnected():
                    break
                iterations += 1
                try:
                    event = await asyncio.wait_for(
                        queue.get(),
                        timeout=HEARTBEAT_INTERVAL_SECONDS,
                    )
                except TimeoutError:
                    yield ': heartbeat\n\n'
                    continue

                data = event.get('data') if isinstance(event, dict) else None
                if not isinstance(data, dict):
                    continue
                if not notification_service.matches_scope(data, username, role):
                    continue
                if data.get('category') in muted:
                    continue
                delivered += 1
                yield f'event: notification\ndata: {json.dumps(data, ensure_ascii=False)}\n\n'
        finally:
            notification_service.event_bus.unsubscribe(sub_id)

    return StreamingResponse(
        event_generator(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no',
        },
    )
