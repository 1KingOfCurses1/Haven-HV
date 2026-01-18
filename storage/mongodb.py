"""
MongoDB Connection Manager
==========================

Async MongoDB connection using Motor for the Haven application.

This module provides:
- Global async MongoDB client initialization
- Connection pooling via Motor
- Database and collection access helpers
- Graceful shutdown handling

SETUP:
------
1. Set MONGODB_URI in your .env file
2. Call init_mongodb() on application startup
3. Call close_mongodb() on application shutdown

USAGE:
------
    from storage.mongodb import init_mongodb, get_db, get_collection
    
    # On startup
    await init_mongodb()
    
    # Get database
    db = get_db()
    
    # Get collection
    users = get_collection("users")
    
    # Perform operations
    await users.insert_one({"name": "test"})

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import os
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection

from core.config import config


# Global MongoDB client and database
_client: Optional[AsyncIOMotorClient] = None
_db: Optional[AsyncIOMotorDatabase] = None


async def init_mongodb() -> None:
    """
    Initialize MongoDB connection.
    
    Call once on application startup.
    Reads MONGODB_URI from environment or config.
    """
    global _client, _db
    
    # Get URI from environment or config
    uri = os.environ.get("MONGODB_URI", "")
    if not uri:
        uri = getattr(config.database, 'mongodb_uri', '')
    
    if not uri:
        raise ValueError(
            "MONGODB_URI not configured. "
            "Get your connection string from https://cloud.mongodb.com/"
        )
    
    # Get database name
    db_name = os.environ.get("MONGODB_DATABASE", "")
    if not db_name:
        db_name = getattr(config.database, 'mongodb_database', 'haven')
    
    # Create client with connection pooling
    _client = AsyncIOMotorClient(
        uri,
        maxPoolSize=50,
        minPoolSize=10,
        serverSelectionTimeoutMS=5000
    )
    
    # Get database reference
    _db = _client[db_name]
    
    # Verify connection
    await _client.admin.command('ping')
    print(f"[MongoDB] Connected to database: {db_name}")
    
    # Create indexes for common queries
    await _ensure_indexes()


async def _ensure_indexes() -> None:
    """Create necessary indexes for efficient queries."""
    if _db is None:
        return
    
    try:
        # Users collection indexes
        users = _db["users"]
        await users.create_index("username", unique=True)
        await users.create_index("email", sparse=True)
        await users.create_index("github_id", sparse=True)
        await users.create_index("google_id", sparse=True)
        
        # Sessions collection indexes (with TTL for auto-expiration)
        sessions = _db["sessions"]
        await sessions.create_index("token", unique=True)
        await sessions.create_index("user_id")
        await sessions.create_index("expires_at", expireAfterSeconds=0)  # TTL index
        
        # Repositories collection indexes
        repos = _db["repositories"]
        await repos.create_index("url")
        await repos.create_index("user_id")
        await repos.create_index([("user_id", 1), ("url", 1)], unique=True)
        
        # Conversations collection indexes
        conversations = _db["conversations"]
        await conversations.create_index("repo_id")
        await conversations.create_index("user_id")
        await conversations.create_index([("repo_id", 1), ("user_id", 1)])
        
        # Messages collection indexes
        messages = _db["messages"]
        await messages.create_index("conversation_id")
        await messages.create_index([("conversation_id", 1), ("created_at", 1)])
        
        # Files collection indexes
        files = _db["files"]
        await files.create_index("repo_id")
        await files.create_index([("repo_id", 1), ("path", 1)])
        
        # Code entities collection indexes
        entities = _db["code_entities"]
        await entities.create_index("file_id")
        await entities.create_index([("file_id", 1), ("type", 1)])
        
        # Questions collection indexes
        questions = _db["questions"]
        await questions.create_index("repo_id")
        await questions.create_index([("repo_id", 1), ("asked_at", -1)])
        
        # Graphs collection indexes
        graphs = _db["graphs"]
        await graphs.create_index("repo_id", unique=True)
        
        print("[MongoDB] Indexes created successfully")
        
    except Exception as e:
        # Indexes might already exist, that's fine
        print(f"[MongoDB] Index creation note: {e}")


async def close_mongodb() -> None:
    """
    Close MongoDB connection.
    
    Call on application shutdown.
    """
    global _client, _db
    
    if _client is not None:
        _client.close()
        _client = None
        _db = None
        print("[MongoDB] Connection closed")


def get_db() -> AsyncIOMotorDatabase:
    """
    Get the MongoDB database instance.
    
    Returns:
        AsyncIOMotorDatabase instance
        
    Raises:
        RuntimeError: If MongoDB not initialized
    """
    if _db is None:
        raise RuntimeError(
            "MongoDB not initialized. Call init_mongodb() first."
        )
    return _db


def get_collection(name: str) -> AsyncIOMotorCollection:
    """
    Get a MongoDB collection by name.
    
    Args:
        name: Collection name
        
    Returns:
        AsyncIOMotorCollection instance
        
    Raises:
        RuntimeError: If MongoDB not initialized
    """
    db = get_db()
    return db[name]


async def is_mongodb_available() -> bool:
    """
    Check if MongoDB is configured and reachable.
    
    Returns:
        True if MongoDB is available, False otherwise
    """
    try:
        uri = os.environ.get("MONGODB_URI", "")
        if not uri:
            return False
        
        client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=5000)
        await client.admin.command('ping')
        client.close()
        return True
    except Exception:
        return False


# Helper function for atomic operations
async def with_transaction(operations):
    """
    Execute operations within a transaction.
    
    Note: Requires MongoDB replica set (Atlas clusters support this).
    
    Args:
        operations: Async callable that takes a session parameter
        
    Returns:
        Result of the operations
    """
    if _client is None:
        raise RuntimeError("MongoDB not initialized")
    
    async with await _client.start_session() as session:
        async with session.start_transaction():
            result = await operations(session)
            return result
