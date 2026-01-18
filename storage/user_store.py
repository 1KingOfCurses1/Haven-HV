"""
User Data Store
===============

High-performance data access layer for User entities.

This module provides a comprehensive suite of CRUD operations and utility
functions for managing user accounts, authentication providers, and
profile information. It serves as the bridge between the application
logic and the underlying MongoDB database.

CORE RESPONSIBILITIES:
----------------------
1. ACCOUNT MANAGEMENT: Creating and updating user profiles.
2. AUTHENTICATION: Handling Local, GitHub, and Google OAuth identities.
3. SECURITY: Secure password hashing using bcrypt.
4. VALIDATION: Enforcing business rules for usernames and passwords.
5. ACCOUNT LINKING: Merging OAuth identities with existing email accounts.

DATABASE SCHEMA:
----------------
The 'users' collection stores encrypted credentials, OAuth identifiers,
and profile metadata. It is designed to support multiple authentication
methods per user while maintaining a single identity.

USAGE:
------
    # Registration
    user = await create_local_user("jdoe", "Secret123!", "jdoe@example.com")
    
    # OAuth Authentication
    user = await create_or_update_github_user(
        github_id="12345", 
        username="jdoe",
        avatar_url="https://..."
    )

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import re
from typing import Optional
from datetime import datetime
from dataclasses import dataclass
import enum
import uuid
import bcrypt

from storage.mongodb import get_collection


class AuthProvider(str, enum.Enum):
    """Authentication provider enum."""
    LOCAL = "local"
    GITHUB = "github"
    GOOGLE = "google"


@dataclass
class User:
    """User data class."""
    id: str
    username: str
    email: Optional[str] = None
    auth_provider: str = "local"
    github_id: Optional[str] = None
    google_id: Optional[str] = None
    avatar_url: Optional[str] = None
    access_token: Optional[str] = None
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None


def _doc_to_user(doc: dict) -> User:
    """Convert MongoDB document to User dataclass."""
    return User(
        id=doc["_id"],
        username=doc["username"],
        email=doc.get("email"),
        auth_provider=doc.get("auth_provider", "local"),
        github_id=doc.get("github_id"),
        google_id=doc.get("google_id"),
        avatar_url=doc.get("avatar_url"),
        access_token=doc.get("access_token"),
        created_at=doc.get("created_at"),
        last_login_at=doc.get("last_login_at")
    )


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against a hash."""
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def validate_password(password: str) -> tuple[bool, str]:
    """
    Validate password meets requirements:
    - Minimum 6 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one number
    
    Returns: (is_valid, error_message)
    """
    if len(password) < 6:
        return False, "Password must be at least 6 characters long"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number"
    return True, ""


def validate_username(username: str) -> tuple[bool, str]:
    """
    Validate username:
    - 3-30 characters
    - Alphanumeric and underscores only
    - Must start with a letter
    
    Returns: (is_valid, error_message)
    """
    if len(username) < 3:
        return False, "Username must be at least 3 characters long"
    if len(username) > 30:
        return False, "Username must be at most 30 characters long"
    if not re.match(r'^[a-zA-Z][a-zA-Z0-9_]*$', username):
        return False, "Username must start with a letter and contain only letters, numbers, and underscores"
    return True, ""


# =============================================================================
# LOCAL AUTHENTICATION
# =============================================================================

async def create_local_user(
    username: str,
    password: str,
    email: Optional[str] = None
) -> User:
    """
    Creates a new local user with username/password.
    
    Args:
        username: Unique username
        password: Plain text password (will be hashed)
        email: Optional email for account linking
        
    Returns:
        Created User object
        
    Raises:
        ValueError: If username already exists or validation fails
    """
    # Validate username
    is_valid, error = validate_username(username)
    if not is_valid:
        raise ValueError(error)
    
    # Validate password
    is_valid, error = validate_password(password)
    if not is_valid:
        raise ValueError(error)
    
    users = get_collection("users")
    
    # Check if username exists
    existing = await users.find_one({"username": username})
    if existing:
        raise ValueError("Username already exists")
    
    # Check if email exists (if provided)
    if email:
        existing = await users.find_one({"email": email.lower()})
        if existing:
            raise ValueError("Email already registered")
    
    # Create user document
    now = datetime.utcnow()
    user_doc = {
        "_id": str(uuid.uuid4()),
        "username": username,
        "email": email.lower() if email else None,
        "password_hash": hash_password(password),
        "auth_provider": "local",
        "github_id": None,
        "google_id": None,
        "avatar_url": None,
        "access_token": None,
        "created_at": now,
        "last_login_at": now
    }
    
    await users.insert_one(user_doc)
    return _doc_to_user(user_doc)


async def authenticate_local_user(
    username_or_email: str,
    password: str
) -> Optional[User]:
    """
    Authenticate user with username/email and password.
    
    Args:
        username_or_email: Username or email
        password: Plain text password
        
    Returns:
        User object if authenticated, None otherwise
    """
    users = get_collection("users")
    
    # Find user by username or email
    doc = await users.find_one({
        "$or": [
            {"username": username_or_email},
            {"email": username_or_email.lower()}
        ]
    })
    
    if not doc or not doc.get("password_hash"):
        return None
    
    if not verify_password(password, doc["password_hash"]):
        return None
    
    # Update last login
    now = datetime.utcnow()
    await users.update_one(
        {"_id": doc["_id"]},
        {"$set": {"last_login_at": now}}
    )
    doc["last_login_at"] = now
    
    return _doc_to_user(doc)


async def get_user_by_username(username: str) -> Optional[User]:
    """Returns user by username."""
    users = get_collection("users")
    doc = await users.find_one({"username": username})
    return _doc_to_user(doc) if doc else None


async def get_user_by_email(email: str) -> Optional[User]:
    """Returns user by email (case-insensitive)."""
    users = get_collection("users")
    doc = await users.find_one({"email": email.lower()})
    return _doc_to_user(doc) if doc else None


# =============================================================================
# GITHUB OAUTH
# =============================================================================

async def create_or_update_github_user(
    github_id: str,
    username: str,
    email: Optional[str] = None,
    avatar_url: Optional[str] = None,
    access_token: Optional[str] = None
) -> User:
    """
    Creates a new user or updates existing user by GitHub ID.
    Also links to existing account if email matches.
    """
    users = get_collection("users")
    now = datetime.utcnow()
    
    # First check if user exists by GitHub ID
    doc = await users.find_one({"github_id": github_id})
    
    if doc:
        # Update existing user
        update_fields = {
            "username": username,
            "avatar_url": avatar_url,
            "last_login_at": now
        }
        if email:
            update_fields["email"] = email.lower()
        if access_token:
            update_fields["access_token"] = access_token
        
        await users.update_one(
            {"_id": doc["_id"]},
            {"$set": update_fields}
        )
        doc.update(update_fields)
        return _doc_to_user(doc)
    
    # Check if user with same email exists (account linking)
    if email:
        doc = await users.find_one({"email": email.lower()})
        if doc:
            # Link GitHub to existing account
            update_fields = {
                "github_id": github_id,
                "avatar_url": avatar_url,
                "last_login_at": now
            }
            if access_token:
                update_fields["access_token"] = access_token
            
            await users.update_one(
                {"_id": doc["_id"]},
                {"$set": update_fields}
            )
            doc.update(update_fields)
            return _doc_to_user(doc)
    
    # Create new user
    # Make username unique if needed
    base_username = username
    counter = 1
    while True:
        existing = await users.find_one({"username": username})
        if not existing:
            break
        username = f"{base_username}{counter}"
        counter += 1
    
    user_doc = {
        "_id": str(uuid.uuid4()),
        "github_id": github_id,
        "username": username,
        "email": email.lower() if email else None,
        "avatar_url": avatar_url,
        "access_token": access_token,
        "auth_provider": "github",
        "google_id": None,
        "password_hash": None,
        "created_at": now,
        "last_login_at": now
    }
    
    await users.insert_one(user_doc)
    return _doc_to_user(user_doc)


async def get_user_by_github_id(github_id: str) -> Optional[User]:
    """Returns user by GitHub ID."""
    users = get_collection("users")
    doc = await users.find_one({"github_id": github_id})
    return _doc_to_user(doc) if doc else None


# =============================================================================
# GOOGLE OAUTH
# =============================================================================

async def create_or_update_google_user(
    google_id: str,
    email: str,
    name: str,
    picture: Optional[str] = None
) -> User:
    """
    Creates a new user or updates existing user by Google ID.
    Also links to existing account if email matches.
    """
    users = get_collection("users")
    now = datetime.utcnow()
    
    # First check if user exists by Google ID
    doc = await users.find_one({"google_id": google_id})
    
    if doc:
        # Update existing user
        update_fields = {
            "email": email.lower(),
            "avatar_url": picture,
            "last_login_at": now
        }
        
        await users.update_one(
            {"_id": doc["_id"]},
            {"$set": update_fields}
        )
        doc.update(update_fields)
        return _doc_to_user(doc)
    
    # Check if user with same email exists (account linking)
    doc = await users.find_one({"email": email.lower()})
    if doc:
        # Link Google to existing account
        update_fields = {
            "google_id": google_id,
            "avatar_url": picture,
            "last_login_at": now
        }
        
        await users.update_one(
            {"_id": doc["_id"]},
            {"$set": update_fields}
        )
        doc.update(update_fields)
        return _doc_to_user(doc)
    
    # Create new user
    # Generate username from email
    username = email.split('@')[0]
    base_username = username
    counter = 1
    while True:
        existing = await users.find_one({"username": username})
        if not existing:
            break
        username = f"{base_username}{counter}"
        counter += 1
    
    user_doc = {
        "_id": str(uuid.uuid4()),
        "google_id": google_id,
        "username": username,
        "email": email.lower(),
        "avatar_url": picture,
        "auth_provider": "google",
        "github_id": None,
        "access_token": None,
        "password_hash": None,
        "created_at": now,
        "last_login_at": now
    }
    
    await users.insert_one(user_doc)
    return _doc_to_user(user_doc)


async def get_user_by_google_id(google_id: str) -> Optional[User]:
    """Returns user by Google ID."""
    users = get_collection("users")
    doc = await users.find_one({"google_id": google_id})
    return _doc_to_user(doc) if doc else None


# =============================================================================
# GENERAL USER OPERATIONS
# =============================================================================

async def get_user_by_id(user_id: str) -> Optional[User]:
    """Returns user by ID."""
    users = get_collection("users")
    doc = await users.find_one({"_id": user_id})
    return _doc_to_user(doc) if doc else None


# Keep old function for backward compatibility
async def create_or_update_user(
    github_id: str,
    username: str,
    email: Optional[str] = None,
    avatar_url: Optional[str] = None,
    access_token: Optional[str] = None
) -> User:
    """
    Legacy function - redirects to create_or_update_github_user.
    """
    return await create_or_update_github_user(
        github_id=github_id,
        username=username,
        email=email,
        avatar_url=avatar_url,
        access_token=access_token
    )
