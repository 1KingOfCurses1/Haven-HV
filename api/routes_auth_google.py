"""
Google OAuth Routes
===================

API endpoints for Google OAuth authentication.

Endpoints:
    GET /api/auth/google/login    - Redirect to Google OAuth
    GET /api/auth/google/callback - Handle OAuth callback

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
import httpx
import os

from core.config import config
from storage.user_store import create_or_update_google_user
from storage.session_store import create_session

router = APIRouter(prefix="/auth/google", tags=["auth"])

# Google OAuth URLs
GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

# Cookie name for session
SESSION_COOKIE = "haven_session"


def _get_google_client_id() -> str:
    """Get Google Client ID from environment."""
    return os.environ.get("GOOGLE_CLIENT_ID", "")


def _get_google_client_secret() -> str:
    """Get Google Client Secret from environment."""
    return os.environ.get("GOOGLE_CLIENT_SECRET", "")


@router.get("/login")
async def login():
    """
    Redirect user to Google OAuth authorization page.
    """
    client_id = _get_google_client_id()
    if not client_id:
        raise HTTPException(
            status_code=500,
            detail="Google OAuth not configured. Set GOOGLE_CLIENT_ID in .env"
        )
    
    # Build Google OAuth URL
    params = {
        "client_id": client_id,
        "redirect_uri": f"http://localhost:8000/api/auth/google/callback",
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent"
    }
    query = "&".join(f"{k}={v}" for k, v in params.items())
    auth_url = f"{GOOGLE_AUTHORIZE_URL}?{query}"
    
    return RedirectResponse(url=auth_url)


@router.get("/callback")
async def callback(code: str, response: Response):
    """
    Handle Google OAuth callback.
    Exchange code for access token, create/update user, create session.
    """
    client_id = _get_google_client_id()
    client_secret = _get_google_client_secret()
    
    if not client_id or not client_secret:
        raise HTTPException(status_code=500, detail="Google OAuth not configured")
    
    # Exchange code for access token
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": f"http://localhost:8000/api/auth/google/callback"
            }
        )
        
        if token_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get access token")
        
        token_data = token_response.json()
        access_token = token_data.get("access_token")
        
        if not access_token:
            error = token_data.get("error_description", "Unknown error")
            raise HTTPException(status_code=400, detail=f"OAuth error: {error}")
        
        # Get user info from Google
        user_response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"}
        )
        
        if user_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to get user info")
        
        google_user = user_response.json()
    
    # Create or update user in database
    user = await create_or_update_google_user(
        google_id=google_user["id"],
        email=google_user["email"],
        name=google_user.get("name", google_user["email"].split("@")[0]),
        picture=google_user.get("picture")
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