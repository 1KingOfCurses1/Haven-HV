"""
Code Generation Routes
======================

API endpoints for applying refactor plans by generating actual code.

Endpoints:
    POST /api/repos/{id}/refactor/{plan_id}/apply - Apply refactor plan to generate code

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional, List
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from api.routes_auth import require_user
from api.routes_refactor import _refactor_plans
from services.code_generator import get_code_generator
from services.github_service import GitHubService, parse_github_url
from storage.repo_store import get_by_id as get_repo_by_id

# FIXED: Don't use path params in router prefix
router = APIRouter(tags=["generate"])


class ApplyRequest(BaseModel):
    """Request to apply refactor plan."""
    option_id: Optional[str] = None  # If not provided, uses first option
    branch_name: Optional[str] = None  # Branch to apply to (defaults to refactor branch)


class FileChange(BaseModel):
    """A single file change."""
    file_path: str
    status: str  # "success", "error", "skipped"
    message: Optional[str] = None


class ApplyResponse(BaseModel):
    """Response from applying refactor plan."""
    success: bool
    files_changed: int = 0
    files_failed: int = 0
    changes: List[FileChange] = []
    error: Optional[str] = None


@router.post("/repos/{repo_id}/refactor/{plan_id}/apply")
async def apply_refactor_plan(
    request: Request,
    repo_id: str,
    plan_id: str,
    apply_request: ApplyRequest = ApplyRequest()
) -> ApplyResponse:
    """
    Apply a refactor plan by generating and committing code changes.
    
    This will:
    1. For each affected file in the plan
    2. Fetch current content from GitHub
    3. Generate new content using LLM
    4. Commit the changes to the branch
    """
    # Require authentication
    user = await require_user(request)
    
    if not user.access_token:
        raise HTTPException(
            status_code=400,
            detail="GitHub access token not available. Please re-login."
        )
    
    # Get the repository
    repo = await get_repo_by_id(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    # Get the refactor plan
    if plan_id not in _refactor_plans:
        raise HTTPException(status_code=404, detail="Refactor plan not found")
    
    plan_data = _refactor_plans[plan_id]
    plan = plan_data["plan"]
    
    # Verify plan belongs to this repo
    if plan.repo_id != repo_id:
        raise HTTPException(status_code=404, detail="Refactor plan not found for this repository")
    
    # Get the option to use
    option = None
    if apply_request.option_id:
        for opt in plan.options:
            if opt.id == apply_request.option_id:
                option = opt
                break
        if not option:
            raise HTTPException(status_code=404, detail="Option not found in plan")
    else:
        if plan.options:
            option = plan.options[0]
        else:
            raise HTTPException(status_code=400, detail="No options in refactor plan")
    
    # Parse GitHub URL
    owner, repo_name = parse_github_url(repo.url)
    if not owner or not repo_name:
        raise HTTPException(status_code=400, detail="Could not parse GitHub repository URL")
    
    # Use provided branch or default to refactor branch
    branch_name = apply_request.branch_name or f"refactor/{plan_id[:8]}"
    
    # Initialize services
    github = GitHubService(user.access_token)
    code_gen = get_code_generator()
    
    changes: List[FileChange] = []
    files_changed = 0
    files_failed = 0
    
    # Process each affected file
    print(f"APPLY: Option '{option.title}' has {len(option.affected_files)} affected files")
    
    if not option.affected_files:
        return ApplyResponse(
            success=True,
            files_changed=0,
            files_failed=0,
            changes=[],
            error="No affected files in this refactor option. The LLM may not have generated specific file changes."
        )
    
    for affected_file in option.affected_files:
        file_path = affected_file.file_path
        
        try:
            # Get current file content from GitHub
            current_content, file_sha = await github.get_file_content(
                owner, repo_name, file_path, branch_name
            )
            
            if current_content is None:
                # File doesn't exist, might be a new file
                current_content = ""
                file_sha = None
            
            # Build context from the refactor plan
            context = f"""
## Refactor Plan Context
**Option:** {option.title}
**Description:** {option.description}
**This file's role:** {affected_file.change_description}
"""
            
            # Generate new content
            result = await code_gen.generate_file_changes(
                file_path=file_path,
                current_content=current_content,
                instruction=affected_file.change_description,
                context=context
            )
            
            if not result.success:
                print(f"ERROR generating {file_path}: {result.error}")
                changes.append(FileChange(
                    file_path=file_path,
                    status="error",
                    message=result.error
                ))
                files_failed += 1
                continue
            
            # Commit the changes to GitHub
            commit_success, commit_error = await github.create_or_update_file(
                owner=owner,
                repo=repo_name,
                path=file_path,
                content=result.new_content,
                message=f"[Haven] {affected_file.change_description}",
                branch=branch_name,
                sha=file_sha
            )
            
            if commit_success:
                print(f"SUCCESS committed {file_path}")
                changes.append(FileChange(
                    file_path=file_path,
                    status="success",
                    message=result.explanation
                ))
                files_changed += 1
            else:
                print(f"ERROR committing {file_path}: {commit_error}")
                changes.append(FileChange(
                    file_path=file_path,
                    status="error",
                    message=f"Failed to commit: {commit_error}"
                ))
                files_failed += 1
                
        except Exception as e:
            print(f"EXCEPTION processing {file_path}: {e}")
            changes.append(FileChange(
                file_path=file_path,
                status="error",
                message=str(e)
            ))
            files_failed += 1
    
    return ApplyResponse(
        success=files_failed == 0,
        files_changed=files_changed,
        files_failed=files_failed,
        changes=changes
    )