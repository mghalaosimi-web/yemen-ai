from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, Header, Query, Cookie
from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, Any
from app.services.auth_service import decode_token
from backend.services import source_registry

router=APIRouter(prefix="/api/sources",tags=["source-intelligence"])

def claims(authorization: Optional[str]=Header(default=None), yemen_ai_token: Optional[str]=Cookie(default=None)):
    token=authorization[7:] if authorization and authorization.startswith("Bearer ") else yemen_ai_token
    if not token: raise HTTPException(401,"Authentication required")
    return decode_token(token)

def actor(user=Depends(claims)):
    return str(user.get("sub","")), str(user.get("role","user"))

class SourceCreate(BaseModel):
    title:str=Field(min_length=1,max_length=300)
    url:str=Field(default="",max_length=2048)
    canonical_url:str=Field(default="",max_length=2048)
    source_type:str=Field(default="web",max_length=40)
    publisher:str=Field(default="",max_length=300)
    author:str=Field(default="",max_length=300)
    published_at:str=Field(default="",max_length=80)
    updated_at:str=Field(default="",max_length=80)
    language:str=Field(default="",max_length=12)
    external_id:str=Field(default="",max_length=300)
    access_scope:str=Field(default="public")
    license:str=Field(default="",max_length=300)
    metadata:dict[str,Any]=Field(default_factory=dict)

class EvidenceCreate(BaseModel):
    content:str=Field(min_length=1,max_length=30000)
    chunk_index:int=Field(default=0,ge=0,le=100000)
    page_number:Optional[int]=Field(default=None,ge=1)
    section_path:str=Field(default="",max_length=500)
    extraction_method:str=Field(default="text",max_length=40)
    language:str=Field(default="",max_length=12)

@router.get("")
def sources(limit:int=Query(default=50,ge=1,le=100), identity=Depends(actor)):
    return {"items":source_registry.list_sources(identity[0],identity[1],limit)}

@router.get("/{source_id}")
def source_detail(source_id:str,identity=Depends(actor)):
    item=source_registry.get_source(source_id,identity[0],identity[1])
    if not item:raise HTTPException(404,"Source not found")
    return item

@router.post("",status_code=201)
def create_source(payload:SourceCreate, identity=Depends(actor)):
    try:return source_registry.register_source(payload.model_dump(),identity[0],identity[1])
    except PermissionError as exc:raise HTTPException(403,str(exc))
    except ValueError as exc:raise HTTPException(422,str(exc))

@router.post("/{source_id}/evidence",status_code=201)
def create_evidence(source_id:str,payload:EvidenceCreate,identity=Depends(actor)):
    try:return source_registry.add_evidence(source_id,payload.content,identity[0],identity[1],**payload.model_dump(exclude={"content"}))
    except LookupError as exc:raise HTTPException(404,str(exc))
    except PermissionError as exc:raise HTTPException(403,str(exc))
    except ValueError as exc:raise HTTPException(422,str(exc))

@router.get("/evidence/{evidence_id}")
def evidence(evidence_id:str,identity=Depends(actor)):
    item=source_registry.get_evidence(evidence_id,identity[0],identity[1])
    if not item:raise HTTPException(404,"Evidence not found")
    return item
