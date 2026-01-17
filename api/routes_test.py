"""
Test Routes
===========

API endpoints for running tests in a repository.

Endpoints:
    POST /api/repos/{id}/test - Run tests
    GET /api/repos/{id}/test/status - Get test run status

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.test_runner import get_test_runner
from storage.repo_store import get_by_id as get_repo_by_id

# FIXED: Don't use path params in router prefix
router = APIRouter(tags=["test"])


class TestRunRequest(BaseModel):
    """Request to run tests."""
    timeout_seconds: int = 300


class FileChange(BaseModel):
    """Represents a change to a file."""
    path: str
    status: str


class TestRunResponse(BaseModel):
    """Response from running tests."""
    success: bool
    framework: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int = 0
    tests_passed: int = 0
    tests_failed: int = 0
    tests_skipped: int = 0
    error: Optional[str] = None


@router.post("/repos/{repo_id}/test")
async def run_tests(
    repo_id: str,
    request: TestRunRequest = TestRunRequest()
) -> TestRunResponse:
    """
    Run tests for a repository.
    
    This will:
    1. Detect the test framework
    2. Execute the appropriate test command
    3. Return the results
    """
    # Get the repository
    repo = await get_repo_by_id(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    if not repo.local_path:
        raise HTTPException(
            status_code=400,
            detail="Repository not cloned. Please analyze the repository first."
        )
    
    print(f"TEST: Running tests in {repo.local_path}")
    
    # Run tests
    runner = get_test_runner()
    result = await runner.run_tests(
        repo_path=repo.local_path,
        timeout_seconds=request.timeout_seconds
    )
    
    return TestRunResponse(
        success=result.success,
        framework=result.framework,
        exit_code=result.exit_code,
        stdout=result.stdout,
        stderr=result.stderr,
        duration_ms=result.duration_ms,
        tests_passed=result.tests_passed,
        tests_failed=result.tests_failed,
        tests_skipped=result.tests_skipped,
        error=result.error
    )


@router.get("/repos/{repo_id}/test/detect")
async def detect_test_framework(repo_id: str):
    """
    Detect the test framework for a repository without running tests.
    """
    repo = await get_repo_by_id(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    if not repo.local_path:
        raise HTTPException(
            status_code=400,
            detail="Repository not cloned. Please analyze the repository first."
        )
    
    runner = get_test_runner()
    config = await runner.detect_framework(repo.local_path)
    
    return {
        "framework": config.framework.value,
        "command": config.command,
        "detected": config.framework.value != "unknown"
    }