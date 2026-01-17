"""
Repository Routes
=================

API endpoints for repository management.

This module provides the REST API endpoints for creating, reading,
updating, and deleting repositories. It handles:

- Creating repositories from GitHub URLs
- Checking repository processing status
- Getting repository details and file structure
- Deleting repositories and associated data

ENDPOINTS:
    POST   /repos           - Create new repository
    GET    /repos           - List all repositories
    GET    /repos/{id}      - Get repository details
    GET    /repos/{id}/status - Get processing status
    DELETE /repos/{id}      - Delete repository
    GET    /repos/{id}/structure - Get file tree

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Request
from pydantic import BaseModel, Field
from api.security import limiter

router = APIRouter(prefix="/repos", tags=["repositories"])


# =============================================================================
# Request/Response Models
# =============================================================================

class CreateRepoRequest(BaseModel):
    """Request to create a new repository."""
    url: str = Field(..., description="GitHub repository URL")
    branch: Optional[str] = Field(None, description="Branch to analyze (default: main)")


class RepoResponse(BaseModel):
    """Repository response with full details."""
    id: str
    name: str
    url: str
    status: str
    error_message: Optional[str] = None
    file_count: int = 0
    line_count: int = 0
    languages: list[str] = []
    created_at: str
    analyzed_at: Optional[str] = None


class StatusResponse(BaseModel):
    """Repository status response."""
    status: str
    progress: int
    message: str


class FileInfo(BaseModel):
    """File information."""
    id: str
    path: str
    language: str
    line_count: int


class StructureResponse(BaseModel):
    """File structure response."""
    files: list[FileInfo]
    total_files: int
    total_lines: int


class RepoListResponse(BaseModel):
    """Repository list response."""
    repositories: list[RepoResponse]
    total: int


# =============================================================================
# Background Processing
# =============================================================================

async def process_repository_background(repo_id: str, branch: Optional[str] = None):
    """Background task to process repository by ID."""
    from core.orchestrator import orchestrator
    try:
        print(f"[START] Starting background processing for repo_id={repo_id}")
        await orchestrator.process_repository(repo_id, branch)
        print(f"[OK] Background processing complete for repo_id={repo_id}")
    except Exception as e:
        print(f"[ERROR] Background processing error: {e}")
        import traceback
        traceback.print_exc()


# =============================================================================
# Endpoints
# =============================================================================

@router.post("", status_code=201)
@limiter.limit("5/minute")
async def create_repository(
    request: Request,
    create_request: CreateRepoRequest
):
    """
    Create a new repository for analysis.
    
    Runs the full analysis pipeline (may take a few minutes for large repos).
    Repository is owned by the authenticated user.
    """
    from ingestion.git_service import validate_url, get_base_repo_url
    from storage.repo_store import create, get_by_url, update_status
    from models.repository import RepositoryCreate, RepoStatus
    from core.orchestrator import orchestrator
    from api.routes_auth import get_optional_user
    
    # Get current user (None for guests)
    user = await get_optional_user(request)
    user_id = user.id if user else None
    print(f"[AUTH] User: {user.username if user else 'GUEST'} (id={user_id})")
    
    # Normalize URL (handle deep links)
    original_url = create_request.url
    create_request.url = get_base_repo_url(create_request.url)
    
    print(f"\n{'='*50}")
    print(f"NEW REQUEST: {original_url}")
    if create_request.url != original_url:
        print(f"NORMALIZED TO: {create_request.url}")
    print(f"{'='*50}")
    
    # Validate URL format
    if not validate_url(create_request.url):
        print(f"ERROR: Invalid URL: {create_request.url}")
        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub URL. Expected format: https://github.com/owner/repo"
        )
    
    print(f"OK: URL validated")
    
    # Check if user already has this repo analyzed
    # get_by_url now filters by user_id, so only returns THIS user's repo if exists
    existing = await get_by_url(create_request.url, user_id=user_id)
    if existing:
        print(f"INFO: Repository already exists for this user: {existing.id}")
        status_value = existing.status.value if hasattr(existing.status, 'value') else existing.status
        if status_value == "error" or status_value == "pending":
            # Delete old record and reprocess
            print(f"RETRY: Deleting old record to reprocess")
            from storage.repo_store import delete
            await delete(existing.id)
        else:
            # Return consistent response format matching successful analysis
            print(f"EXISTING: Returning existing repo with status={status_value}")
            return {
                "id": existing.id,
                "name": existing.name,
                "url": existing.url,
                "status": status_value,
                "file_count": existing.file_count or 0,
                "line_count": existing.line_count or 0,
                "languages": existing.languages or [],
                "message": "Repository already analyzed"
            }
    
    # Create new repository record for this user
    # (other users may have the same URL, that's fine with composite unique constraint)
    print(f"DB: Creating repository record for user {user_id}...")
    repo = await create(RepositoryCreate(url=create_request.url, branch=create_request.branch), user_id=user_id)
    print(f"OK: Created repository: {repo.id}")
    
    # Run processing INLINE (not in background) for debugging
    print(f"START: Starting inline processing for repo_id={repo.id}...")
    try:
        # Pass repo.id instead of URL - orchestrator will load the repo record by ID
        result = await orchestrator.process_repository(repo.id, create_request.branch)
        print(f"OK: Processing complete!")
        return {
            "id": result.id,
            "name": result.name,
            "url": result.url,
            "status": result.status.value if hasattr(result.status, 'value') else result.status,
            "message": "Repository analyzed successfully"
        }
    except Exception as e:
        print(f"ERROR: Processing failed: {e}")
        import traceback
        traceback.print_exc()
        # Update status to error
        await update_status(repo.id, RepoStatus.ERROR, str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {str(e)}"
        )


@router.get("")
async def list_repositories(
    request: Request,
    limit: int = 100,
    offset: int = 0
) -> RepoListResponse:
    """
    List repositories for the current user.
    
    SECURITY: Only returns repos owned by the authenticated user.
    Returns empty list for unauthenticated requests.
    """
    from core.orchestrator import orchestrator
    from api.routes_auth import get_optional_user
    
    # Get current user (None if not authenticated)
    user = await get_optional_user(request)
    user_id = user.id if user else None
    
    # Get repos filtered by user_id
    repos = await orchestrator.list_repositories(limit, offset, user_id=user_id)
    
    return RepoListResponse(
        repositories=[
            RepoResponse(
                id=r.id,
                name=r.name,
                url=r.url,
                status=r.status.value if hasattr(r.status, 'value') else r.status,
                error_message=r.error_message,
                file_count=r.file_count,
                line_count=r.line_count,
                languages=r.languages,
                created_at=r.created_at.isoformat(),
                analyzed_at=r.analyzed_at.isoformat() if r.analyzed_at else None
            )
            for r in repos
        ],
        total=len(repos)
    )


@router.get("/{repo_id}")
async def get_repository(repo_id: str) -> RepoResponse:
    """Get repository details by ID."""
    from core.orchestrator import orchestrator
    
    repo = await orchestrator.get_repository(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    return RepoResponse(
        id=repo.id,
        name=repo.name,
        url=repo.url,
        status=repo.status.value if hasattr(repo.status, 'value') else repo.status,
        error_message=repo.error_message,
        file_count=repo.file_count,
        line_count=repo.line_count,
        languages=repo.languages,
        created_at=repo.created_at.isoformat(),
        analyzed_at=repo.analyzed_at.isoformat() if repo.analyzed_at else None
    )


@router.get("/{repo_id}/status")
async def get_repository_status(repo_id: str) -> StatusResponse:
    """
    Get repository processing status.
    
    Use this endpoint to poll for progress during analysis.
    """
    from core.orchestrator import orchestrator
    
    status = await orchestrator.get_repository_status(repo_id)
    if not status:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    return StatusResponse(
        status=status["status"].value if hasattr(status["status"], 'value') else status["status"],
        progress=status["progress"],
        message=status["message"]
    )


@router.delete("/{repo_id}", status_code=204)
async def delete_repository(repo_id: str):
    """
    Delete repository and all associated data.
    
    This removes:
    - Database records
    - Graph data
    - Vector embeddings
    - Local files
    """
    from core.orchestrator import orchestrator
    
    deleted = await orchestrator.delete_repository(repo_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    return None


@router.get("/{repo_id}/structure")
async def get_repository_structure(repo_id: str) -> StructureResponse:
    """Get file tree structure for a repository."""
    from core.orchestrator import orchestrator
    
    structure = await orchestrator.get_file_structure(repo_id)
    if not structure:
        raise HTTPException(status_code=404, detail="Repository not found or not analyzed")
    
    return StructureResponse(
        files=[
            FileInfo(
                id=f["id"],
                path=f["path"],
                language=f["language"],
                line_count=f["line_count"]
            )
            for f in structure["files"]
        ],
        total_files=structure["total_files"],
        total_lines=structure["total_lines"]
    )