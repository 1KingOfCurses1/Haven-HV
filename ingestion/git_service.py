"""
Git Service
===========

Handles all Git operations for repository cloning and management.

This module provides the interface between the AI Repo Tool and Git
repositories. It handles:

- Validating GitHub repository URLs
- Cloning repositories with shallow clones for performance
- Detecting default branches
- Cleaning up cloned repositories
- Calculating repository sizes

Key Functions:
    validate_url(url): Validates GitHub repository URL format
    extract_repo_info(url): Extracts owner and repo name from URL
    clone(url, target_path, branch): Clones repository to local path
    get_default_branch(url): Determines the default branch
    cleanup(path): Removes cloned repository directory
    get_repo_size_mb(path): Calculates repository size in MB

Exceptions:
    GitError: Base exception for Git operations
    GitCloneError: Repository not found or access denied
    GitTimeoutError: Clone operation timed out
    GitSizeError: Repository exceeds size limit

Usage:
    from ingestion.git_service import clone, validate_url
    
    if validate_url(url):
        await clone(url, "/tmp/repos/my-repo")

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import asyncio
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from core.config import config


class GitError(Exception):
    """Base exception for Git operations."""
    pass


class GitCloneError(GitError):
    """Repository doesn't exist or is private."""
    pass


class GitTimeoutError(GitError):
    """Clone took too long."""
    pass


class GitSizeError(GitError):
    """Repository exceeds max size limit."""
    pass


# GitHub URL pattern - support standard, .git, and deep links (blob/tree/etc)
GITHUB_URL_PATTERN = re.compile(
    r'^https?://github\.com/([\w.-]+)/([\w.-]+)(?:/.*)?$'
)


def validate_url(url: str) -> bool:
    """
    Validates that URL is a valid GitHub repository URL.
    Returns True if valid, False otherwise.
    """
    url = url.split("?")[0].split("#")[0] # Strip queries and fragments
    return bool(GITHUB_URL_PATTERN.match(url.rstrip("/")))


def get_base_repo_url(url: str) -> str:
    """
    Extracts the base repository URL from a GitHub link.
    Handles blob/tree/pull paths.
    
    Example:
    https://github.com/user/repo/blob/main/app.py -> https://github.com/user/repo
    """
    url = url.split("?")[0].split("#")[0].rstrip("/")
    match = GITHUB_URL_PATTERN.match(url)
    if not match:
        return url
        
    owner, repo = match.groups()
    # Remove .git extension if present
    if repo.endswith(".git"):
        repo = repo[:-4]
        
    return f"https://github.com/{owner}/{repo}"


def extract_repo_info(url: str) -> tuple[str, str]:
    """
    Extracts owner and repo name from GitHub URL.

    Returns:
        Tuple of (owner, repo_name)
    """
    base_url = get_base_repo_url(url)
    parts = base_url.split("/")
    return parts[-2], parts[-1]


async def clone(url: str, target_path: str, branch: Optional[str] = None) -> None:
    """
    Clones a repository to the specified path.
    Validates URL format before cloning.
    Raises GitCloneError if clone fails.
    """
    if not validate_url(url):
        raise GitCloneError(f"Invalid GitHub URL: {url}")

    # Ensure target directory exists
    Path(target_path).parent.mkdir(parents=True, exist_ok=True)

    # Inject GitHub token for private repos if configured
    clone_url = url
    if config.git.github_token and "github.com" in url:
        # Format: https://TOKEN@github.com/owner/repo
        clone_url = url.replace("https://github.com", f"https://{config.git.github_token}@github.com")

    # Build git clone command
    cmd = ["git", "clone", "--depth", "1"]  # Shallow clone for speed
    if branch:
        cmd.extend(["--branch", branch])
    cmd.extend([clone_url, target_path])

    def run_clone():
        """Synchronous clone function to run in thread."""
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=config.git.clone_timeout_seconds
            )
            return result
        except subprocess.TimeoutExpired:
            raise GitTimeoutError(
                f"Clone timed out after {config.git.clone_timeout_seconds} seconds"
            )
        except FileNotFoundError:
            raise GitCloneError("Git is not installed or not in PATH")

    try:
        # Run in thread pool for async compatibility
        result = await asyncio.to_thread(run_clone)
        
        if result.returncode != 0:
            error_msg = result.stderr.strip()
            if "not found" in error_msg.lower() or "404" in error_msg:
                raise GitCloneError(f"Repository not found: {url}")
            raise GitCloneError(f"Clone failed: {error_msg}")
    except (GitTimeoutError, GitCloneError):
        raise


async def get_default_branch(url: str) -> str:
    """
    Returns the default branch name for a repository (main, master, etc).
    """
    if not validate_url(url):
        raise GitCloneError(f"Invalid GitHub URL: {url}")

    cmd = ["git", "ls-remote", "--symref", url, "HEAD"]

    def run_ls_remote():
        """Synchronous ls-remote to run in thread."""
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            return result
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return None

    try:
        result = await asyncio.to_thread(run_ls_remote)
        
        if result is None or result.returncode != 0:
            return "main"  # Default fallback

        output = result.stdout
        # Parse output like: ref: refs/heads/main	HEAD
        match = re.search(r'ref: refs/heads/(\S+)', output)
        if match:
            return match.group(1)

        return "main"

    except Exception:
        return "main"


def cleanup(path: str) -> None:
    """
    Removes a cloned repository directory.
    """
    if os.path.exists(path):
        shutil.rmtree(path, ignore_errors=True)


def get_repo_size_mb(path: str) -> float:
    """
    Returns the size of a directory in MB.
    """
    total_size = 0
    for dirpath, dirnames, filenames in os.walk(path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            if os.path.exists(fp):
                total_size += os.path.getsize(fp)

    return total_size / (1024 * 1024)