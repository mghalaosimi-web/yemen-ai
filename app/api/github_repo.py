"""FastAPI routes for secure GitHub Repository connection, browsing, scanning, and development."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.routes import get_claims, get_optional_claims
from app.services.github_workspace import (
    ai_develop_repo,
    ai_plan_multi_file_repo,
    commit_file_change,
    connect_github,
    create_branch,
    create_pull_request,
    disconnect_github,
    get_github_status,
    get_repo_tree,
    list_branches,
    list_commits,
    list_pull_requests,
    list_user_repos,
    merge_pull_request,
    read_repo_file,
    scan_repo_file,
    search_github_repos,
)

router = APIRouter(prefix="/api/github", tags=["github"])
_CLAIMS_DEP = Depends(get_claims)
_OPTIONAL_CLAIMS_DEP = Depends(get_optional_claims)


def _actor(claims: dict[str, Any] | None) -> str:
    if claims and claims.get("sub"):
        return str(claims["sub"])
    return "guest"


class ConnectGitHubRequest(BaseModel):
    token: str = Field(min_length=10, max_length=300)
    write_enabled: bool = False
    default_repo: str | None = Field(default=None, max_length=200)


class ScanRepoFileRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    ref: str = Field(default="main", max_length=120)


class CreateBranchRequest(BaseModel):
    new_branch: str = Field(min_length=1, max_length=120)
    from_branch: str = Field(default="main", max_length=120)
    confirm: bool = False


class CommitFileRequest(BaseModel):
    branch: str = Field(min_length=1, max_length=120)
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=500000)
    message: str = Field(min_length=1, max_length=300)
    sha: str | None = Field(default=None, max_length=80)
    confirm: bool = False


class CreatePRRequest(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    head: str = Field(min_length=1, max_length=120)
    base: str = Field(default="main", max_length=120)
    body: str = Field(default="", max_length=4000)
    confirm: bool = False


@router.get("/status")
def github_status(claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    return get_github_status(_actor(claims))


@router.post("/connect")
async def github_connect(req: ConnectGitHubRequest, claims: dict[str, Any] = _CLAIMS_DEP):
    try:
        status = await connect_github(
            _actor(claims),
            req.token,
            write_enabled=req.write_enabled,
            default_repo=req.default_repo,
        )
        return {"status": "ok", "github": status}
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/disconnect")
def github_disconnect(claims: dict[str, Any] = _CLAIMS_DEP):
    return {"status": "ok", "github": disconnect_github(_actor(claims))}


@router.get("/repos")
async def github_repos(claims: dict[str, Any] = _CLAIMS_DEP):
    try:
        return {"repos": await list_user_repos(_actor(claims))}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/repos/{owner}/{repo}/branches")
async def github_branches(owner: str, repo: str, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return {"branches": await list_branches(_actor(claims), owner, repo)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/repos/{owner}/{repo}/commits")
async def github_commits(owner: str, repo: str, branch: str = "main", claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return {"commits": await list_commits(_actor(claims), owner, repo, branch)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/repos/{owner}/{repo}/tree")
async def github_tree(owner: str, repo: str, ref: str = "main", claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return {"tree": await get_repo_tree(_actor(claims), owner, repo, ref)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/repos/{owner}/{repo}/file")
async def github_file(owner: str, repo: str, path: str, ref: str = "main", claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return await read_repo_file(_actor(claims), owner, repo, path, ref)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/repos/{owner}/{repo}/scan")
async def github_scan_file(owner: str, repo: str, req: ScanRepoFileRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return await scan_repo_file(_actor(claims), owner, repo, req.path, req.ref)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/repos/{owner}/{repo}/branch")
async def github_create_branch(owner: str, repo: str, req: CreateBranchRequest, claims: dict[str, Any] = _CLAIMS_DEP):
    try:
        return {"status": "ok", **(await create_branch(_actor(claims), owner, repo, new_branch=req.new_branch, from_branch=req.from_branch, confirm=req.confirm))}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/repos/{owner}/{repo}/commit")
async def github_commit(owner: str, repo: str, req: CommitFileRequest, claims: dict[str, Any] = _CLAIMS_DEP):
    try:
        return {
            "status": "ok",
            **(await commit_file_change(
                _actor(claims),
                owner,
                repo,
                branch=req.branch,
                path=req.path,
                content=req.content,
                message=req.message,
                sha=req.sha,
                confirm=req.confirm,
            )),
        }
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/repos/{owner}/{repo}/pr")
async def github_create_pr(owner: str, repo: str, req: CreatePRRequest, claims: dict[str, Any] = _CLAIMS_DEP):
    try:
        return {
            "status": "ok",
            **(await create_pull_request(
                _actor(claims),
                owner,
                repo,
                title=req.title,
                head=req.head,
                base=req.base,
                body=req.body,
                confirm=req.confirm,
            )),
        }
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


class MergePRRequest(BaseModel):
    merge_method: str = Field(default="squash", max_length=20)
    commit_title: str | None = Field(default=None, max_length=200)
    confirm: bool = False


class AIDevelopRequest(BaseModel):
    instruction: str = Field(min_length=2, max_length=2000)
    path: str | None = Field(default=None, max_length=500)
    ref: str = Field(default="main", max_length=120)


@router.get("/search")
async def github_search(q: str, limit: int = 12, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return {"items": await search_github_repos(_actor(claims), q, limit=limit)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/repos/{owner}/{repo}/pulls")
async def github_list_pulls(owner: str, repo: str, state: str = "open", claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return {"pulls": await list_pull_requests(_actor(claims), owner, repo, state=state)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/repos/{owner}/{repo}/pulls/{pull_number}/merge")
async def github_merge_pr(owner: str, repo: str, pull_number: int, req: MergePRRequest, claims: dict[str, Any] = _CLAIMS_DEP):
    try:
        return {
            "status": "ok",
            **(await merge_pull_request(
                _actor(claims),
                owner,
                repo,
                pull_number,
                merge_method=req.merge_method,
                commit_title=req.commit_title,
                confirm=req.confirm,
            )),
        }
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/repos/{owner}/{repo}/ai-develop")
async def github_ai_develop(owner: str, repo: str, req: AIDevelopRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return await ai_develop_repo(
            _actor(claims),
            owner,
            repo,
            instruction=req.instruction,
            path=req.path,
            ref=req.ref,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


class AIMultiPlanRequest(BaseModel):
    instruction: str = Field(min_length=2, max_length=2000)
    paths: list[str] | None = None
    ref: str = Field(default="main", max_length=120)


@router.post("/repos/{owner}/{repo}/ai-plan")
async def github_ai_plan(owner: str, repo: str, req: AIMultiPlanRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS_DEP):
    try:
        return await ai_plan_multi_file_repo(
            _actor(claims),
            owner,
            repo,
            instruction=req.instruction,
            paths=req.paths,
            ref=req.ref,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
