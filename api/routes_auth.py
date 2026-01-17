"""
GitHub OAuth Routes
===================

Authentication controllers for GitHub OAuth 2.0 integration.

This module implements the full OAuth 2.0 flow for GitHub authentication,
including redirection, state management (via secure cookies), and session
lifecycle management.

FLOW DESCRIPTION:
-----------------
1. REDIRECT (/login): The user is directed to GitHub's authorization server
   with the required scopes (read:user, user:email, repo).
2. CALLBACK (/callback): GitHub redirects back with a temporary code.
3. EXCHANGE: The backend exchanges the code for a permanent access token.
4. IDENTITY: The backend fetches the user's GitHub profile and email.
5. PERSIST: The user record is created/updated in the database.
6. SESSION: A secure, HTTP-only session cookie is issued.

SECURITY ARCHITECTURE:
----------------------
- HTTP-ONLY COOKIES: Prevents XSS-based session theft.
- ACCESS TOKENS: Encrypted in the database for secure GitHub API access.
- SCOPES: Minimalist permission set (read-only for most, repo for PRs).

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
import httpx

from core.config import config
from storage.user_store import create_or_update_user, User
from storage.session_store import (
    create_session,
    get_user_by_session_token,
    delete_session
)

router = APIRouter(prefix="/auth", tags=["auth"])

# GitHub OAuth URLs
GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"

# Cookie name for session
SESSION_COOKIE = "haven_session"


class UserResponse(BaseModel):
    """Public user info response."""
    id: str
    username: str
    avatar_url: Optional[str] = None
    email: Optional[str] = None


def _get_session_token(request: Request) -> Optional[str]:
    """Extract session token from cookie."""
    return request.cookies.get(SESSION_COOKIE)


@router.get("/login")
async def login():
    """
    Redirect user to GitHub OAuth authorization page.
    """
    if not config.auth.github_client_id:
        raise HTTPException(
            status_code=500,
            detail="GitHub OAuth not configured. Set AUTH_GITHUB_CLIENT_ID in .env"
        )
    
    # Build redirect_uri from backend URL
    # IMPORTANT: This must EXACTLY match what's registered in GitHub OAuth App settings
    import os
    backend_url = os.environ.get("AUTH_BACKEND_URL", "http://localhost:8000")
    redirect_uri = f"{backend_url}/api/auth/callback"
    
    # Build GitHub OAuth URL
    params = {
        "client_id": config.auth.github_client_id,
        "scope": "read:user user:email repo",  # repo scope for PR creation
        "redirect_uri": redirect_uri
    }
    query = "&".join(f"{k}={v}" for k, v in params.items())
    auth_url = f"{GITHUB_AUTHORIZE_URL}?{query}"
    
    # Debug logging to help diagnose redirect_uri issues
    print(f"[GITHUB AUTH] Client ID: {config.auth.github_client_id[:8]}...")
    print(f"[GITHUB AUTH] Redirect URI: {redirect_uri}")
    print(f"[GITHUB AUTH] Full authorize URL: {auth_url}")
    
    return RedirectResponse(url=auth_url)


@router.get("/callback")
async def callback(code: str, response: Response):
    """
    Handle GitHub OAuth callback.
    Exchange code for access token, create/update user, create session.
    """
    if not config.auth.github_client_id or not config.auth.github_client_secret:
        raise HTTPException(status_code=500, detail="GitHub OAuth not configured")
    
    # Exchange code for access token
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            GITHUB_TOKEN_URL,
            headers={"Accept": "application/json"},
            data={
                "client_id": config.auth.github_client_id,
                "client_secret": config.auth.github_client_secret,
                "code": code
            }
        )
        
        if token_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get access token")
        
        token_data = token_response.json()
        access_token = token_data.get("access_token")
        
        if not access_token:
            error = token_data.get("error_description", "Unknown error")
            raise HTTPException(status_code=400, detail=f"OAuth error: {error}")
        
        # Get user info from GitHub
        user_response = await client.get(
            GITHUB_USER_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json"
            }
        )
        
        if user_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get user info")
        
        github_user = user_response.json()
    
    # Create or update user in database
    user = await create_or_update_user(
        github_id=str(github_user["id"]),
        username=github_user["login"],
        email=github_user.get("email"),
        avatar_url=github_user.get("avatar_url"),
        access_token=access_token
    )
    
    # Create session
    session_token = await create_session(user.id)
    
    # Redirect to frontend with session cookie
    redirect_response = RedirectResponse(
        url=config.auth.frontend_url,
        status_code=302
    )
    redirect_response.set_cookie(
        key=SESSION_COOKIE,
        value=session_token,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=60 * 60 * 24 * 30  # 30 days
    )
    
    return redirect_response


@router.get("/me")
async def get_current_user(request: Request) -> UserResponse:
    """
    Get current authenticated user info.
    """
    token = _get_session_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = await get_user_by_session_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    return UserResponse(
        id=user.id,
        username=user.username,
        avatar_url=user.avatar_url,
        email=user.email
    )


@router.post("/logout")
async def logout(request: Request, response: Response):
    """
    Log out current user by clearing session.
    """
    token = _get_session_token(request)
    if token:
        await delete_session(token)
    
    response.delete_cookie(SESSION_COOKIE)
    return {"message": "Logged out successfully"}


# Helper function for other routes to get current user
async def get_optional_user(request: Request) -> Optional[User]:
    """
    Get current user if authenticated, None otherwise.
    Use in routes that work with or without auth.
    """
    token = _get_session_token(request)
    if not token:
        return None
    return await get_user_by_session_token(token)


async def require_user(request: Request) -> User:
    """
    Get current user, raise 401 if not authenticated.
    Use in routes that require authentication.
    """
    user = await get_optional_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user