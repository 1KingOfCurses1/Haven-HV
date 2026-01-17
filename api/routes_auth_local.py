"""
Local Authentication Routes
============================

API endpoints for username/password authentication.

Endpoints:
    POST /api/auth/register - Create new account
    POST /api/auth/login    - Login with username/password or email/password

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, EmailStr

from storage.user_store import (
    create_local_user, 
    authenticate_local_user,
    validate_password,
    validate_username
)
from storage.session_store import create_session

router = APIRouter(prefix="/auth", tags=["auth"])

# Cookie name for session
SESSION_COOKIE = "haven_session"


class RegisterRequest(BaseModel):
    """Registration request body."""
    username: str
    password: str
    email: Optional[str] = None


class LoginRequest(BaseModel):
    """Login request body."""
    username_or_email: str
    password: str


class AuthResponse(BaseModel):
    """Authentication response."""
    message: str
    user: dict


@router.post("/register")
async def register(request: RegisterRequest, response: Response) -> AuthResponse:
    """
    Register a new user with username and password.
    Email is optional but allows email login and OAuth linking.
    """
    try:
        # Create the user
        user = await create_local_user(
            username=request.username,
            password=request.password,
            email=request.email
        )
        
        # Create session
        session_token = await create_session(user.id)
        
        # Set session cookie
        response.set_cookie(
            key=SESSION_COOKIE,
            value=session_token,
            httponly=True,
            secure=False,  # Set to True in production with HTTPS
            samesite="lax",
            max_age=60 * 60 * 24 * 30  # 30 days
        )
        
        return AuthResponse(
            message="Registration successful",
            user={
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "avatar_url": user.avatar_url
            }
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/login")
async def login(request: LoginRequest, response: Response) -> AuthResponse:
    """
    Login with username/password or email/password.
    """
    user = await authenticate_local_user(
        username_or_email=request.username_or_email,
        password=request.password
    )
    
    if not user:
        raise HTTPException(
            status_code=401, 
            detail="Invalid username/email or password"
        )
    
    # Create session
    session_token = await create_session(user.id)
    
    # Set session cookie
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session_token,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=60 * 60 * 24 * 30  # 30 days
    )
    
    return AuthResponse(
        message="Login successful",
        user={
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "avatar_url": user.avatar_url
        }
    )


@router.post("/validate-password")
async def validate_password_endpoint(password: str):
    """
    Validate a password without creating an account.
    Useful for real-time validation feedback.
    """
    is_valid, error = validate_password(password)
    return {"valid": is_valid, "error": error if not is_valid else None}


@router.post("/validate-username")
async def validate_username_endpoint(username: str):
    """
    Validate a username without creating an account.
    Useful for real-time validation feedback.
    """
    is_valid, error = validate_username(username)
    return {"valid": is_valid, "error": error if not is_valid else None}