"""
Database Connection
===================

MongoDB database connection and initialization.

This module provides the database foundation for the Haven application,
now using MongoDB instead of SQLite. It includes:
- Async MongoDB client initialization via Motor
- Database and collection access
- Automatic index creation on startup

Key Functions:
    init_db(): Initialize MongoDB connection and create indexes
    close_db(): Close MongoDB connection
    get_db(): Get MongoDB database instance
    get_collection(): Get a MongoDB collection by name

Usage:
    from storage.db import init_db, get_db, get_collection
    
    # On application startup
    await init_db()
    
    # Get a collection
    users = get_collection("users")
    
    # Perform operations
    await users.find_one({"username": "test"})

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from storage.mongodb import (
    init_mongodb,
    close_mongodb,
    get_db as get_mongodb_db,
    get_collection,
    is_mongodb_available
)


async def init_db(reset: bool = False) -> None:
    """
    Initializes MongoDB connection.
    Creates indexes if they don't exist.
    Call once on application startup.
    
    Args:
        reset: If True, drops all collections first (for development/testing)
    """
    await init_mongodb()
    
    if reset:
        # Drop all collections for a fresh start
        db = get_mongodb_db()
        collections = await db.list_collection_names()
        for coll_name in collections:
            await db.drop_collection(coll_name)
        print("[MongoDB] All collections dropped for reset")
        # Re-initialize to recreate indexes
        await init_mongodb()


async def close_db() -> None:
    """
    Closes MongoDB connection.
    Call on application shutdown.
    """
    await close_mongodb()


def get_db():
    """
    Get the MongoDB database instance.
    
    Returns:
        AsyncIOMotorDatabase instance
    """
    return get_mongodb_db()


# Re-export for backward compatibility
__all__ = [
    'init_db',
    'close_db',
    'get_db',
    'get_collection',
    'is_mongodb_available'
]