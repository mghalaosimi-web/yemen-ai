from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.routes import get_claims
from backend.services.provider_manager import (
    delete_provider_key,
    list_capabilities,
    list_provider_keys,
    save_provider_key,
    select_provider_with_failover,
    test_provider_key,
)

providers_router = APIRouter(prefix="/api/providers", tags=["providers"])


class ProviderKeyCreate(BaseModel):
    provider: str
    api_key: str
    owner_scope: str = "user"
    priority: int = 10


class RoutingSelectRequest(BaseModel):
    requires_tools: bool = False
    requires_vision: bool = False
    requires_audio: bool = False
    min_context: int = 0
    preferred_provider: str | None = None


@providers_router.get("/keys")
def api_list_provider_keys(claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    is_admin = claims.get("role") == "admin"
    return {"keys": list_provider_keys(user_id=user_id, is_admin=is_admin)}


@providers_router.post("/keys")
def api_save_provider_key(payload: ProviderKeyCreate, claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    is_admin = claims.get("role") == "admin"
    # Server-enforced owner_scope: non-admins can NEVER create admin-scoped keys
    enforced_scope = "admin" if (is_admin and payload.owner_scope == "admin") else "user"
    try:
        created = save_provider_key(
            provider=payload.provider,
            api_key=payload.api_key,
            owner_scope=enforced_scope,
            user_id=user_id,
            priority=payload.priority,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"key": created}


@providers_router.delete("/keys/{key_id}")
def api_delete_provider_key(key_id: str, claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    is_admin = claims.get("role") == "admin"
    deleted = delete_provider_key(key_id=key_id, user_id=user_id, is_admin=is_admin)
    if not deleted:
        raise HTTPException(status_code=404, detail="Provider key not found")
    return {"deleted": True, "id": key_id}


@providers_router.post("/keys/{key_id}/test")
def api_test_provider_key(key_id: str, claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    is_admin = claims.get("role") == "admin"
    res = test_provider_key(key_id=key_id, user_id=user_id, is_admin=is_admin)
    if not res:
        raise HTTPException(status_code=404, detail="Provider key not found")
    return {"result": res}


@providers_router.get("/capabilities")
def api_list_capabilities(claims=Depends(get_claims)):
    return {"capabilities": list_capabilities()}


@providers_router.post("/routing")
def api_select_routing(payload: RoutingSelectRequest, claims=Depends(get_claims)):
    selected = select_provider_with_failover(
        requires_tools=payload.requires_tools,
        requires_vision=payload.requires_vision,
        requires_audio=payload.requires_audio,
        min_context=payload.min_context,
        preferred_provider=payload.preferred_provider,
    )
    if not selected:
        raise HTTPException(status_code=503, detail="No matching provider satisfies capability requirements")
    return {"selected": selected}
