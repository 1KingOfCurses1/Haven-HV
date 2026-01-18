"""
Context Builder
===============

Builds LLM context with scoped memory injection using retrieval-based approach.

This module constructs prompts by:
1. Always: System prompt + USER_GLOBAL facts
2. If repo selected: + REPO_SHARED facts
3. If in chat: + last N messages + rolling summary
4. TOP-K relevant memories via keyword matching

This controls latency and token usage by injecting only relevant context.

Author: Shan Truong
Last Edited: 2026-01-18
"""

from typing import Optional, List
from dataclasses import dataclass, field
from datetime import datetime

from models.memory import MemoryScope, MemoryRecord, UserGlobalKeys
from storage.memory_store import memory_store, MemoryStore
from cache.memory_cache import memory_cache


@dataclass
class PromptContext:
    """
    Assembled context for LLM prompt.
    
    Contains all scoped memories and chat history ready for injection.
    """
    # User profile (always included)
    user_global: dict = field(default_factory=dict)
    
    # Repo-specific context (included when repo is relevant)
    repo_shared: dict = field(default_factory=dict)
    
    # Chat history
    recent_messages: List[dict] = field(default_factory=list)
    chat_summary: str = ""
    
    # Metadata
    user_id: str = ""
    repo_id: Optional[str] = None
    conversation_id: Optional[str] = None
    
    def get_user_name(self) -> Optional[str]:
        """Get user's preferred name if available."""
        return self.user_global.get(UserGlobalKeys.PREFERRED_NAME) or \
               self.user_global.get("display_name")  # Legacy key
    
    def format_user_profile_section(self) -> str:
        """Format USER_GLOBAL facts for prompt injection."""
        if not self.user_global:
            return ""
        
        lines = ["USER PROFILE (global, use for personalization):"]
        
        # Priority order for profile fields
        key_labels = {
            UserGlobalKeys.PREFERRED_NAME: "Name",
            "display_name": "Name",  # Legacy
            UserGlobalKeys.PRONOUNS: "Pronouns",
            UserGlobalKeys.SCHOOL: "School",
            UserGlobalKeys.ROLE: "Role",
            UserGlobalKeys.EXPERIENCE_LEVEL: "Experience",
            UserGlobalKeys.TONE_PREFERENCE: "Tone preference",
            UserGlobalKeys.VERBOSITY_PREFERENCE: "Verbosity preference"
        }
        
        for key, label in key_labels.items():
            if key in self.user_global and self.user_global[key]:
                lines.append(f"- {label}: {self.user_global[key]}")
        
        # Add any other custom facts
        seen = set(key_labels.keys())
        for key, value in self.user_global.items():
            if key not in seen and value:
                lines.append(f"- {key.replace('_', ' ').title()}: {value}")
        
        return "\n".join(lines) + "\n" if len(lines) > 1 else ""
    
    def format_repo_context_section(self, repo_metadata: dict) -> str:
        """Format REPO_SHARED facts + metadata for prompt injection."""
        lines = ["REPOSITORY CONTEXT (local to this repo):"]
        
        # Basic repo metadata
        lines.append(f"- Name: {repo_metadata.get('name', 'Unknown')}")
        lines.append(f"- Owner: {repo_metadata.get('owner', 'Unknown')}")
        if repo_metadata.get('url'):
            lines.append(f"- URL: {repo_metadata['url']}")
        if repo_metadata.get('file_count'):
            lines.append(f"- Stats: {repo_metadata.get('file_count', 0)} files, {repo_metadata.get('line_count', 0)} lines")
        
        # Repo-shared memories
        if self.repo_shared:
            lines.append("")
            lines.append("Established Context:")
            for key, value in self.repo_shared.items():
                lines.append(f"- {key.replace('_', ' ').title()}: {value}")
        
        return "\n".join(lines) + "\n"
    
    def format_history_section(self) -> str:
        """Format chat history for prompt injection."""
        parts = []
        
        if self.chat_summary:
            parts.append(f"Conversation Summary (prior context):\n{self.chat_summary}\n")
        
        if self.recent_messages:
            msg_lines = []
            for msg in self.recent_messages[-10:]:  # Last 10 messages max
                role = "User" if msg.get("role") == "user" else "Assistant"
                content = msg.get("content", "")[:500]  # Truncate long messages
                if len(msg.get("content", "")) > 500:
                    content += "..."
                msg_lines.append(f"{role}: {content}")
            
            if msg_lines:
                parts.append("Recent Conversation:\n" + "\n---\n".join(msg_lines) + "\n")
        
        return "\n".join(parts) if parts else ""


class ContextBuilder:
    """
    Builds LLM context with scoped memory injection.
    
    Uses read-through caching for performance.
    """
    
    async def _get_cached_or_fetch(
        self,
        scope: MemoryScope,
        identity_key: str
    ) -> dict:
        """
        Get memories from cache or fetch from DB.
        
        Implements read-through caching pattern.
        """
        # Try cache first
        cached = memory_cache.get(scope, identity_key)
        if cached is not None:
            return cached
        
        # Cache miss - fetch from DB
        memories = await memory_store.get_memories_as_dict(identity_key, scope)
        
        # Populate cache
        memory_cache.set(scope, identity_key, memories)
        
        return memories
    
    async def build_context(
        self,
        user_id: str,
        repo_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        recent_messages: Optional[List[dict]] = None,
        chat_summary: str = ""
    ) -> PromptContext:
        """
        Build complete context for LLM prompt.
        
        Args:
            user_id: User ID or session ID for guests
            repo_id: Repository ID (optional)
            conversation_id: Conversation ID (optional)
            recent_messages: List of recent messages [{role, content}]
            chat_summary: Rolling summary of older conversation
            
        Returns:
            PromptContext with all scoped memories
        """
        context = PromptContext(
            user_id=user_id,
            repo_id=repo_id,
            conversation_id=conversation_id,
            recent_messages=recent_messages or [],
            chat_summary=chat_summary
        )
        
        # 1. Always load USER_GLOBAL
        user_identity = user_id
        context.user_global = await self._get_cached_or_fetch(
            MemoryScope.USER_GLOBAL, user_identity
        )
        
        # 2. Load REPO_SHARED if repo_id provided
        if repo_id:
            repo_identity = MemoryStore.build_identity_key(
                MemoryScope.REPO_SHARED, user_id, repo_id=repo_id
            )
            context.repo_shared = await self._get_cached_or_fetch(
                MemoryScope.REPO_SHARED, repo_identity
            )
        
        # 3. CHAT_LOCAL is passed directly (recent_messages, chat_summary)
        #    No DB fetch needed - already handled by conversation_store
        
        return context
    
    async def invalidate_cache(
        self,
        scope: MemoryScope,
        user_id: str,
        repo_id: Optional[str] = None,
        conversation_id: Optional[str] = None
    ) -> None:
        """
        Invalidate cache after a write operation.
        
        Call this after saving new memories to ensure consistency.
        """
        if scope == MemoryScope.USER_GLOBAL:
            memory_cache.invalidate(scope, user_id)
        elif scope == MemoryScope.REPO_SHARED:
            identity_key = MemoryStore.build_identity_key(
                scope, user_id, repo_id=repo_id
            )
            memory_cache.invalidate(scope, identity_key)
        elif scope == MemoryScope.CHAT_LOCAL:
            if conversation_id:
                memory_cache.invalidate(scope, conversation_id)


# Singleton instance
context_builder = ContextBuilder()
