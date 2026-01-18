"""
Memory Cache
============

TTL-based LRU caching layer for Haven's memory system.

This is a READ-THROUGH cache - all writes go to DB, cache accelerates reads.
Cache misses trigger DB fetch and cache population.

CACHE CONFIGURATION:
- USER_GLOBAL: 24h TTL, 200 entries
- REPO_SHARED: 6h TTL, 200 entries
- CHAT_LOCAL: In-memory only (messages + summary)

Author: Shan Truong
Last Edited: 2026-01-18
"""

from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from collections import OrderedDict
import threading

from models.memory import MemoryScope


class TTLCache:
    """
    Thread-safe TTL-based LRU cache.
    
    Entries expire after TTL seconds and are evicted when max size is reached.
    """
    
    def __init__(self, maxsize: int = 200, ttl_seconds: int = 86400):
        """
        Args:
            maxsize: Maximum number of entries
            ttl_seconds: Time-to-live in seconds
        """
        self.maxsize = maxsize
        self.ttl = timedelta(seconds=ttl_seconds)
        self._cache: OrderedDict[str, tuple[Any, datetime]] = OrderedDict()
        self._lock = threading.Lock()
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.
        
        Returns None if not found or expired.
        """
        with self._lock:
            if key not in self._cache:
                return None
            
            value, expiry = self._cache[key]
            
            # Check expiration
            if datetime.utcnow() > expiry:
                del self._cache[key]
                return None
            
            # Move to end (LRU)
            self._cache.move_to_end(key)
            return value
    
    def set(self, key: str, value: Any) -> None:
        """
        Set value in cache with TTL.
        """
        with self._lock:
            expiry = datetime.utcnow() + self.ttl
            
            # Remove if exists (to update position)
            if key in self._cache:
                del self._cache[key]
            
            # Evict oldest if at capacity
            while len(self._cache) >= self.maxsize:
                self._cache.popitem(last=False)
            
            self._cache[key] = (value, expiry)
    
    def invalidate(self, key: str) -> bool:
        """
        Remove key from cache.
        
        Returns True if key existed.
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    def clear(self) -> int:
        """
        Clear all entries.
        
        Returns number of entries cleared.
        """
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            return count
    
    def __len__(self) -> int:
        return len(self._cache)
    
    def stats(self) -> dict:
        """Get cache statistics."""
        with self._lock:
            now = datetime.utcnow()
            valid = sum(1 for _, (_, exp) in self._cache.items() if exp > now)
            return {
                "size": len(self._cache),
                "maxsize": self.maxsize,
                "valid_entries": valid,
                "ttl_seconds": self.ttl.total_seconds()
            }


class MemoryCache:
    """
    Scoped memory cache with different TTLs per scope.
    
    Usage:
        cache = MemoryCache()
        
        # Try cache first
        memories = cache.get(MemoryScope.USER_GLOBAL, user_id)
        if memories is None:
            # Cache miss - fetch from DB
            memories = await memory_store.get_memories_as_dict(user_id, scope)
            cache.set(MemoryScope.USER_GLOBAL, user_id, memories)
    """
    
    def __init__(self):
        # USER_GLOBAL: 24 hour TTL
        self._user_global = TTLCache(maxsize=200, ttl_seconds=86400)
        
        # REPO_SHARED: 6 hour TTL
        self._repo_shared = TTLCache(maxsize=200, ttl_seconds=21600)
        
        # CHAT_LOCAL: 1 hour TTL (short-lived)
        self._chat_local = TTLCache(maxsize=500, ttl_seconds=3600)
    
    def _get_cache(self, scope: MemoryScope) -> TTLCache:
        """Get the cache for a scope."""
        if scope == MemoryScope.USER_GLOBAL:
            return self._user_global
        elif scope == MemoryScope.REPO_SHARED:
            return self._repo_shared
        elif scope == MemoryScope.CHAT_LOCAL:
            return self._chat_local
        else:
            raise ValueError(f"Unknown scope: {scope}")
    
    def get(self, scope: MemoryScope, identity_key: str) -> Optional[Dict[str, str]]:
        """
        Get cached memories for an identity.
        
        Returns:
            Dict of {key: value} or None if not cached
        """
        cache = self._get_cache(scope)
        return cache.get(identity_key)
    
    def set(self, scope: MemoryScope, identity_key: str, memories: Dict[str, str]) -> None:
        """
        Cache memories for an identity.
        
        Args:
            scope: Memory scope
            identity_key: Unique identifier
            memories: Dict of {key: value}
        """
        cache = self._get_cache(scope)
        cache.set(identity_key, memories)
    
    def invalidate(self, scope: MemoryScope, identity_key: str) -> bool:
        """
        Invalidate cache for an identity.
        
        Call this after any write operation.
        
        Returns:
            True if entry existed
        """
        cache = self._get_cache(scope)
        return cache.invalidate(identity_key)
    
    def invalidate_all(self, identity_key: str) -> int:
        """
        Invalidate all scopes for an identity.
        
        Returns:
            Number of entries invalidated
        """
        count = 0
        for scope in MemoryScope:
            if self.invalidate(scope, identity_key):
                count += 1
        return count
    
    def stats(self) -> dict:
        """Get statistics for all caches."""
        return {
            "user_global": self._user_global.stats(),
            "repo_shared": self._repo_shared.stats(),
            "chat_local": self._chat_local.stats()
        }


# Singleton instance
memory_cache = MemoryCache()
