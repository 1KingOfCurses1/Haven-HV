"""
Memory Store
============

MongoDB storage for Haven's scoped memory system.

Provides CRUD operations for structured memory records with proper
scope isolation and identity-based keying.

COLLECTIONS:
- user_global_memory: Keyed by user_id
- repo_shared_memory: Keyed by user_id + repo_id
- chat_local_memory: Keyed by conversation_id

Author: Shan Truong
Last Edited: 2026-01-18
"""

from typing import Optional, List
from datetime import datetime

from models.memory import MemoryScope, MemoryRecord, MemoryQuery
from storage.mongodb import get_collection


class MemoryStore:
    """
    MongoDB storage for scoped memory records.
    
    All writes go directly to DB (cache is read-through only).
    """
    
    # Collection names for each scope
    COLLECTIONS = {
        MemoryScope.USER_GLOBAL: "user_global_memory",
        MemoryScope.REPO_SHARED: "repo_shared_memory",
        MemoryScope.CHAT_LOCAL: "chat_local_memory"
    }
    
    def _get_collection(self, scope: MemoryScope):
        """Get MongoDB collection for scope."""
        return get_collection(self.COLLECTIONS[scope])
    
    @staticmethod
    def build_identity_key(
        scope: MemoryScope,
        user_id: str,
        repo_id: Optional[str] = None,
        conversation_id: Optional[str] = None
    ) -> str:
        """
        Build the identity key for a memory record.
        
        - USER_GLOBAL: user_id
        - REPO_SHARED: user_id::repo_id
        - CHAT_LOCAL: conversation_id
        """
        if scope == MemoryScope.USER_GLOBAL:
            return user_id
        elif scope == MemoryScope.REPO_SHARED:
            if not repo_id:
                raise ValueError("repo_id required for REPO_SHARED scope")
            return f"{user_id}::{repo_id}"
        elif scope == MemoryScope.CHAT_LOCAL:
            if not conversation_id:
                raise ValueError("conversation_id required for CHAT_LOCAL scope")
            return conversation_id
        else:
            raise ValueError(f"Unknown scope: {scope}")
    
    async def save_memory(
        self,
        identity_key: str,
        scope: MemoryScope,
        key: str,
        value: str,
        confidence: float = 1.0,
        source_message_id: Optional[str] = None,
        ttl: Optional[int] = None
    ) -> MemoryRecord:
        """
        Save or update a memory record.
        
        If a record with the same key exists:
        - If new confidence >= existing, overwrite
        - If new confidence < existing, keep existing (conflict resolution)
        
        Args:
            identity_key: Unique identifier for the scope
            scope: Memory scope
            key: Memory key (e.g., "preferred_name")
            value: Memory value
            confidence: Confidence level (0.0-1.0)
            source_message_id: Message that created this memory
            ttl: Time-to-live in seconds
            
        Returns:
            Created/updated MemoryRecord
        """
        collection = self._get_collection(scope)
        now = datetime.utcnow()
        
        # Check for existing record
        existing = await collection.find_one({
            "identity_key": identity_key,
            "key": key
        })
        
        # Conflict resolution: only overwrite if new confidence >= existing
        if existing and existing.get("confidence", 0) > confidence:
            print(f"[MEMORY] Keeping existing {key} (confidence {existing['confidence']} > {confidence})")
            return MemoryRecord.from_dict({
                **existing,
                "scope": scope.value
            })
        
        record = MemoryRecord(
            scope=scope,
            key=key,
            value=value,
            confidence=confidence,
            source_message_id=source_message_id,
            created_at=existing.get("created_at", now) if existing else now,
            updated_at=now,
            ttl=ttl
        )
        
        doc = {
            "identity_key": identity_key,
            **record.to_dict()
        }
        
        await collection.update_one(
            {"identity_key": identity_key, "key": key},
            {"$set": doc},
            upsert=True
        )
        
        print(f"[MEMORY] Saved {scope.value}/{key} = {value[:50]}{'...' if len(value) > 50 else ''}")
        return record
    
    async def get_memory(
        self,
        identity_key: str,
        scope: MemoryScope,
        key: str
    ) -> Optional[MemoryRecord]:
        """
        Get a single memory record.
        
        Args:
            identity_key: Unique identifier for the scope
            scope: Memory scope
            key: Memory key
            
        Returns:
            MemoryRecord or None if not found
        """
        collection = self._get_collection(scope)
        
        doc = await collection.find_one({
            "identity_key": identity_key,
            "key": key
        })
        
        if doc:
            return MemoryRecord.from_dict({**doc, "scope": scope.value})
        return None
    
    async def get_all_memories(
        self,
        identity_key: str,
        scope: MemoryScope,
        min_confidence: float = 0.0,
        limit: int = 50
    ) -> List[MemoryRecord]:
        """
        Get all memory records for an identity.
        
        Args:
            identity_key: Unique identifier for the scope
            scope: Memory scope
            min_confidence: Minimum confidence threshold
            limit: Maximum records to return
            
        Returns:
            List of MemoryRecords
        """
        collection = self._get_collection(scope)
        
        cursor = collection.find({
            "identity_key": identity_key,
            "confidence": {"$gte": min_confidence}
        }).limit(limit)
        
        records = []
        async for doc in cursor:
            records.append(MemoryRecord.from_dict({**doc, "scope": scope.value}))
        
        return records
    
    async def get_memories_as_dict(
        self,
        identity_key: str,
        scope: MemoryScope
    ) -> dict:
        """
        Get all memories as a simple key-value dict.
        Convenience method for prompt building.
        
        Returns:
            Dict of {key: value}
        """
        records = await self.get_all_memories(identity_key, scope)
        return {r.key: r.value for r in records}
    
    async def delete_memory(
        self,
        identity_key: str,
        scope: MemoryScope,
        key: str
    ) -> bool:
        """
        Delete a memory record.
        
        Returns:
            True if deleted, False if not found
        """
        collection = self._get_collection(scope)
        
        result = await collection.delete_one({
            "identity_key": identity_key,
            "key": key
        })
        
        return result.deleted_count > 0
    
    async def delete_all_memories(
        self,
        identity_key: str,
        scope: MemoryScope
    ) -> int:
        """
        Delete all memories for an identity.
        
        Returns:
            Number of records deleted
        """
        collection = self._get_collection(scope)
        
        result = await collection.delete_many({
            "identity_key": identity_key
        })
        
        return result.deleted_count
    
    async def query_memories(self, query: MemoryQuery) -> List[MemoryRecord]:
        """
        Query memories with optional filters.
        
        Args:
            query: MemoryQuery object with filters
            
        Returns:
            List of matching MemoryRecords
        """
        collection = self._get_collection(query.scope)
        
        filter_doc = {
            "identity_key": query.identity_key,
            "confidence": {"$gte": query.min_confidence}
        }
        
        if query.keys:
            filter_doc["key"] = {"$in": query.keys}
        
        cursor = collection.find(filter_doc).limit(query.limit)
        
        records = []
        async for doc in cursor:
            records.append(MemoryRecord.from_dict({**doc, "scope": query.scope.value}))
        
        return records


# Singleton instance
memory_store = MemoryStore()
