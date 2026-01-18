"""
Profile Store
=============

MongoDB storage for user profile facts (display name, preferences).

This is separate from user authentication - it stores "facts" the user
has shared during conversation that should persist across sessions.

USAGE:
------
    from storage.profile_store import profile_store
    
    # Save a fact
    await profile_store.save_fact(user_id, "display_name", "Shan")
    
    # Get a fact
    name = await profile_store.get_fact(user_id, "display_name")
    
    # Get display name (convenience)
    name = await profile_store.get_display_name(user_id)

Author: Shan Truong
Last Edited: 2026-01-18
"""

from typing import Optional
from datetime import datetime

from storage.mongodb import get_collection


class ProfileStore:
    """Store and retrieve user profile facts."""
    
    def __init__(self):
        self._collection_name = "user_profiles"
    
    def _get_collection(self):
        """Get the MongoDB collection."""
        return get_collection(self._collection_name)
    
    async def save_fact(
        self,
        user_id: str,
        key: str,
        value: str
    ) -> None:
        """
        Save a profile fact for a user.
        
        Args:
            user_id: User ID or session ID for guests
            key: Fact key (e.g., "display_name", "location")
            value: Fact value
        """
        collection = self._get_collection()
        
        await collection.update_one(
            {"user_id": user_id},
            {
                "$set": {
                    f"facts.{key}": value,
                    "updated_at": datetime.utcnow()
                },
                "$setOnInsert": {
                    "user_id": user_id,
                    "created_at": datetime.utcnow()
                }
            },
            upsert=True
        )
    
    async def get_fact(
        self,
        user_id: str,
        key: str
    ) -> Optional[str]:
        """
        Get a profile fact for a user.
        
        Args:
            user_id: User ID or session ID
            key: Fact key
            
        Returns:
            Fact value or None if not found
        """
        collection = self._get_collection()
        
        doc = await collection.find_one(
            {"user_id": user_id},
            {f"facts.{key}": 1}
        )
        
        if doc and "facts" in doc:
            return doc["facts"].get(key)
        return None
    
    async def get_display_name(self, user_id: str) -> Optional[str]:
        """
        Convenience method to get user's display name.
        
        Args:
            user_id: User ID or session ID
            
        Returns:
            Display name or None
        """
        return await self.get_fact(user_id, "display_name")
    
    async def get_all_facts(self, user_id: str) -> dict:
        """
        Get all profile facts for a user.
        
        Args:
            user_id: User ID or session ID
            
        Returns:
            Dictionary of all facts
        """
        collection = self._get_collection()
        
        doc = await collection.find_one({"user_id": user_id})
        
        if doc and "facts" in doc:
            return doc["facts"]
        return {}
    
    async def delete_fact(self, user_id: str, key: str) -> bool:
        """
        Delete a specific fact.
        
        Args:
            user_id: User ID or session ID
            key: Fact key to delete
            
        Returns:
            True if deleted, False if not found
        """
        collection = self._get_collection()
        
        result = await collection.update_one(
            {"user_id": user_id},
            {
                "$unset": {f"facts.{key}": ""},
                "$set": {"updated_at": datetime.utcnow()}
            }
        )
        
        return result.modified_count > 0
    
    async def delete_all_facts(self, user_id: str) -> bool:
        """
        Delete all facts for a user.
        
        Args:
            user_id: User ID or session ID
            
        Returns:
            True if deleted, False if not found
        """
        collection = self._get_collection()
        
        result = await collection.delete_one({"user_id": user_id})
        
        return result.deleted_count > 0


# Singleton instance
profile_store = ProfileStore()
