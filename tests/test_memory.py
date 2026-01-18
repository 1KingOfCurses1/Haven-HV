"""
Memory System Tests
===================

Tests for the scoped memory system including:
- Memory classification (USER_GLOBAL, REPO_SHARED)
- Cache operations (TTL, LRU eviction)
- Context builder

Author: Shan Truong
Last Edited: 2026-01-18
"""

import pytest
from reasoning.intent_router import (
    classify_memory_intent, MemoryIntent, generate_memory_confirmation
)
from cache.memory_cache import TTLCache, MemoryCache
from models.memory import MemoryScope, MemoryRecord


class TestMemoryClassification:
    """Tests for classify_memory_intent function."""
    
    def test_school_detected(self):
        """'I go to Stanford' should be USER_GLOBAL with key='school'."""
        intent, key, value = classify_memory_intent("I go to Stanford University")
        assert intent == MemoryIntent.USER_GLOBAL
        assert key == "school"
        assert "Stanford" in value
    
    def test_study_at_detected(self):
        """'I study at MIT' should be USER_GLOBAL with key='school'."""
        intent, key, value = classify_memory_intent("I study at MIT")
        assert intent == MemoryIntent.USER_GLOBAL
        assert key == "school"
        assert "MIT" in value
    
    def test_role_detected(self):
        """'I am a software engineer' should be USER_GLOBAL with key='role'."""
        intent, key, value = classify_memory_intent("I am a software engineer")
        assert intent == MemoryIntent.USER_GLOBAL
        assert key == "role"
        assert "software engineer" in value.lower()
    
    def test_preference_pattern(self):
        """'I prefer concise answers' should be USER_GLOBAL with key='preference'."""
        intent, key, value = classify_memory_intent("I prefer concise answers")
        assert intent == MemoryIntent.USER_GLOBAL
        assert key == "preference"
        assert "concise" in value
    
    def test_question_not_detected(self):
        """Regular questions should not trigger memory storage."""
        intent, key, value = classify_memory_intent("How do I use this function?")
        assert intent == MemoryIntent.NONE
        assert key is None
        assert value is None
    
    def test_trying_excluded(self):
        """'I am trying to...' should not trigger memory storage."""
        intent, key, value = classify_memory_intent("I am trying to understand the code")
        assert intent == MemoryIntent.NONE
    
    def test_repo_convention_detected(self):
        """'For this project, always use tabs' should be REPO_SHARED."""
        intent, key, value = classify_memory_intent("for this project, always use tabs")
        assert intent == MemoryIntent.REPO_SHARED
        assert key == "convention"


class TestTTLCache:
    """Tests for TTLCache operations."""
    
    def test_set_and_get(self):
        """Basic set/get should work."""
        cache = TTLCache(maxsize=10, ttl_seconds=3600)
        cache.set("test_key", {"name": "Shan"})
        result = cache.get("test_key")
        assert result == {"name": "Shan"}
    
    def test_get_nonexistent(self):
        """Getting nonexistent key should return None."""
        cache = TTLCache(maxsize=10, ttl_seconds=3600)
        result = cache.get("nonexistent")
        assert result is None
    
    def test_invalidate(self):
        """Invalidate should remove key."""
        cache = TTLCache(maxsize=10, ttl_seconds=3600)
        cache.set("test_key", {"name": "Shan"})
        cache.invalidate("test_key")
        result = cache.get("test_key")
        assert result is None
    
    def test_lru_eviction(self):
        """When at capacity, oldest entries should be evicted."""
        cache = TTLCache(maxsize=3, ttl_seconds=3600)
        cache.set("a", 1)
        cache.set("b", 2)
        cache.set("c", 3)
        cache.set("d", 4)  # Should evict "a"
        
        assert cache.get("a") is None
        assert cache.get("b") == 2
        assert cache.get("c") == 3
        assert cache.get("d") == 4


class TestMemoryCache:
    """Tests for scoped MemoryCache."""
    
    def test_user_global_scope(self):
        """USER_GLOBAL cache should work."""
        cache = MemoryCache()
        cache.set(MemoryScope.USER_GLOBAL, "user123", {"name": "Shan"})
        result = cache.get(MemoryScope.USER_GLOBAL, "user123")
        assert result == {"name": "Shan"}
    
    def test_repo_shared_scope(self):
        """REPO_SHARED cache should work."""
        cache = MemoryCache()
        cache.set(MemoryScope.REPO_SHARED, "user123::repo456", {"convention": "tabs"})
        result = cache.get(MemoryScope.REPO_SHARED, "user123::repo456")
        assert result == {"convention": "tabs"}
    
    def test_scopes_isolated(self):
        """Different scopes should be isolated."""
        cache = MemoryCache()
        cache.set(MemoryScope.USER_GLOBAL, "user123", {"name": "Shan"})
        cache.set(MemoryScope.REPO_SHARED, "user123", {"style": "tabs"})
        
        global_result = cache.get(MemoryScope.USER_GLOBAL, "user123")
        repo_result = cache.get(MemoryScope.REPO_SHARED, "user123")
        
        assert global_result == {"name": "Shan"}
        assert repo_result == {"style": "tabs"}


class TestMemoryConfirmation:
    """Tests for memory confirmation responses."""
    
    def test_school_confirmation(self):
        """School confirmation should include the value."""
        response = generate_memory_confirmation("school", "Stanford")
        assert "Stanford" in response
        assert "school" in response.lower()
    
    def test_role_confirmation(self):
        """Role confirmation should include the value."""
        response = generate_memory_confirmation("role", "software engineer")
        assert "software engineer" in response
        assert "role" in response.lower()
