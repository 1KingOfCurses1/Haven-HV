"""
Session Store
=============

CRUD operations for Session records in MongoDB.

This module manages user sessions for authentication.
Sessions are automatically expired using MongoDB TTL indexes.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional
from datetime import datetime, timedelta
import uuid
import secrets

from storage.mongodb import get_collection
from storage.user_store import User, get_user_by_id


async def create_session(user_id: str, days_valid: int = 30) -> str:
    """
    Creates a new session for the user.
    Returns the session token.
    """
    token = secrets.token_urlsafe(32)
    now = datetime.utcnow()
    expires_at = now + timedelta(days=days_valid)
    
    sessions = get_collection("sessions")
    
    session_doc = {
        "_id": str(uuid.uuid4()),
        "user_id": user_id,
        "token": token,
        "created_at": now,
        "expires_at": expires_at
    }
    
    await sessions.insert_one(session_doc)
    return token


async def get_user_by_session_token(token: str) -> Optional[User]:
    """
    Validates session token and returns the associated user.
    Returns None if token is invalid or expired.
    """
    sessions = get_collection("sessions")
    
    # Find valid session (TTL index handles cleanup, but still check expiration)
    session_doc = await sessions.find_one({
        "token": token,
        "expires_at": {"$gt": datetime.utcnow()}
    })
    
    if not session_doc:
        return None
    
    return await get_user_by_id(session_doc["user_id"])


async def delete_session(token: str) -> bool:
    """
    Deletes a session by token.
    Returns True if deleted, False if not found.
    """
    sessions = get_collection("sessions")
    result = await sessions.delete_one({"token": token})
    return result.deleted_count > 0


async def delete_user_sessions(user_id: str) -> int:
    """
    Deletes all sessions for a user.
    Returns count of deleted sessions.
    """
    sessions = get_collection("sessions")
    result = await sessions.delete_many({"user_id": user_id})
    return result.deleted_count


async def cleanup_expired_sessions() -> int:
    """
    Removes all expired sessions.
    Returns count of deleted sessions.
    
    Note: With MongoDB TTL index, this is handled automatically,
    but this function can be called for immediate cleanup.
    """
    sessions = get_collection("sessions")
    result = await sessions.delete_many({
        "expires_at": {"$lte": datetime.utcnow()}
    })
    return result.deleted_count
