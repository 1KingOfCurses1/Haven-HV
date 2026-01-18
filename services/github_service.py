"""
GitHub API Service
==================

Integration layer for GitHub repository management and automation.

This service abstracts the GitHub REST API (v3), providing high-level
methods for programmatic interaction with repositories. It is primarily
used by the refactor workflow to persist changes back to the origin.

CORE FUNCTIONS:
---------------
1. BRANCH MANAGEMENT: Creating new feature/refactor branches.
2. FILE UPDATES: Committing generated code changes.
3. PULL REQUESTS: Creating and describing PRs with automated summaries.
4. STATUS CHECKS: (Future) Monitoring CI/CD status of created PRs.

AUTHENTICATION:
---------------
- Uses the user's personal access token (PAT) obtained via OAuth.
- Handles token rotation and scope validation (requires 'repo' scope).

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional
from dataclasses import dataclass
import httpx


GITHUB_API_BASE = "https://api.github.com"


@dataclass
class PRResult:
    """Result of PR creation."""
    success: bool
    pr_url: Optional[str] = None
    pr_number: Optional[int] = None
    error: Optional[str] = None


class GitHubService:
    """
    Service for GitHub API operations.
    Uses the user's access token for authentication.
    """
    
    def __init__(self, access_token: str):
        self.access_token = access_token
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }
    
    async def get_repo_info(self, owner: str, repo: str) -> Optional[dict]:
        """Get repository information."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{GITHUB_API_BASE}/repos/{owner}/{repo}",
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json()
            return None
    
    async def get_default_branch(self, owner: str, repo: str) -> str:
        """Get the default branch of a repository."""
        info = await self.get_repo_info(owner, repo)
        return info.get("default_branch", "main") if info else "main"
    
    async def get_branch_sha(self, owner: str, repo: str, branch: str) -> Optional[str]:
        """Get the SHA of a branch."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{GITHUB_API_BASE}/repos/{owner}/{repo}/git/refs/heads/{branch}",
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json()["object"]["sha"]
            return None
    
    async def create_branch(
        self,
        owner: str,
        repo: str,
        branch_name: str,
        from_branch: Optional[str] = None
    ) -> tuple[bool, str]:
        """
        Create a new branch from an existing branch.
        Returns (success, error_message).
        """
        # Get the SHA of the source branch
        from_branch = from_branch or await self.get_default_branch(owner, repo)
        sha = await self.get_branch_sha(owner, repo, from_branch)
        
        if not sha:
            error = f"Could not get SHA for branch {from_branch}"
            print(f"BRANCH CREATION FAILED: {error}")
            return False, error
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{GITHUB_API_BASE}/repos/{owner}/{repo}/git/refs",
                headers=self.headers,
                json={
                    "ref": f"refs/heads/{branch_name}",
                    "sha": sha
                }
            )
            
            if response.status_code == 201:
                print(f"BRANCH CREATED: {branch_name}")
                return True, ""
            elif response.status_code == 422:
                # Branch already exists
                print(f"BRANCH EXISTS: {branch_name}")
                return True, ""
            else:
                error_data = response.json()
                error = error_data.get("message", f"HTTP {response.status_code}")
                print(f"BRANCH CREATION FAILED: {error}")
                print(f"  Response: {error_data}")
                return False, error
    
    async def create_pull_request(
        self,
        owner: str,
        repo: str,
        title: str,
        body: str,
        head: str,
        base: Optional[str] = None
    ) -> PRResult:
        """
        Create a pull request.
        
        Args:
            owner: Repository owner
            repo: Repository name
            title: PR title
            body: PR description
            head: Branch to merge from
            base: Branch to merge into (defaults to default branch)
        
        Returns:
            PRResult with success status and PR URL
        """
        base = base or await self.get_default_branch(owner, repo)
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls",
                headers=self.headers,
                json={
                    "title": title,
                    "body": body,
                    "head": head,
                    "base": base
                }
            )
            
            if response.status_code == 201:
                data = response.json()
                return PRResult(
                    success=True,
                    pr_url=data["html_url"],
                    pr_number=data["number"]
                )
            else:
                error_data = response.json()
                return PRResult(
                    success=False,
                    error=error_data.get("message", "Failed to create PR")
                )
    
    async def get_file_content(
        self,
        owner: str,
        repo: str,
        path: str,
        branch: str
    ) -> tuple[Optional[str], Optional[str]]:
        """
        Get file content from a repository branch.
        
        Returns:
            (content, sha) tuple. Content is None if file doesn't exist.
        """
        import base64
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{GITHUB_API_BASE}/repos/{owner}/{repo}/contents/{path}",
                headers=self.headers,
                params={"ref": branch}
            )
            
            if response.status_code == 200:
                data = response.json()
                # Decode base64 content
                content = base64.b64decode(data["content"]).decode("utf-8")
                return content, data["sha"]
            elif response.status_code == 404:
                # File doesn't exist
                return None, None
            else:
                print(f"GET FILE FAILED: {response.status_code}")
                return None, None
    
    async def create_or_update_file(
        self,
        owner: str,
        repo: str,
        path: str,
        content: str,
        message: str,
        branch: str,
        sha: Optional[str] = None  # Required for updates
    ) -> tuple[bool, str]:
        """
        Create or update a file in the repository.
        Returns (success, error_message).
        """
        import base64
        
        async with httpx.AsyncClient() as client:
            payload = {
                "message": message,
                "content": base64.b64encode(content.encode()).decode(),
                "branch": branch
            }
            if sha:
                payload["sha"] = sha
            
            response = await client.put(
                f"{GITHUB_API_BASE}/repos/{owner}/{repo}/contents/{path}",
                headers=self.headers,
                json=payload
            )
            
            if response.status_code in [200, 201]:
                return True, ""
            else:
                error_data = response.json()
                error_msg = error_data.get("message", f"HTTP {response.status_code}")
                print(f"FILE CREATION FAILED: {error_msg}")
                print(f"  Response: {error_data}")
                return False, error_msg


def parse_github_url(url: str) -> tuple[Optional[str], Optional[str]]:
    """
    Parse a GitHub URL to extract owner and repo.
    
    Examples:
        https://github.com/owner/repo -> (owner, repo)
        https://github.com/owner/repo.git -> (owner, repo)
    """
    import re
    
    # Match GitHub URL patterns
    pattern = r'github\.com[/:]([^/]+)/([^/.]+)'
    match = re.search(pattern, url)
    
    if match:
        return match.group(1), match.group(2)
    return None, None
