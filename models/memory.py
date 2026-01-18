"""
Memory Models
=============

Core data structures for Haven's scoped memory system.

MEMORY SCOPES:
- USER_GLOBAL: Persists across all repos and sessions (name, preferences)
- REPO_SHARED: Shared within a repo across chats (conventions, decisions)
- CHAT_LOCAL: Ephemeral per-chat context (current task, temp assumptions)

Author: Shan Truong
Last Edited: 2026-01-18
"""

from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


class MemoryScope(Enum):
    """Memory scope levels for isolation."""
    USER_GLOBAL = "user_global"   # Persists across repos, sessions, reloads
    REPO_SHARED = "repo_shared"   # Shared within a repo, isolated from other repos
    CHAT_LOCAL = "chat_local"     # Ephemeral per-chat, stored for reload recovery


# Standard keys for USER_GLOBAL scope
class UserGlobalKeys:
    """Standard keys for USER_GLOBAL memory."""
    PREFERRED_NAME = "preferred_name"
    PRONOUNS = "pronouns"
    SCHOOL = "school"
    ROLE = "role"
    EXPERIENCE_LEVEL = "experience_level"
    TONE_PREFERENCE = "tone_preference"
    VERBOSITY_PREFERENCE = "verbosity_preference"


# Standard keys for REPO_SHARED scope
class RepoSharedKeys:
    """Standard keys for REPO_SHARED memory."""
    CODING_STYLE = "coding_style"
    ARCHITECTURE_DECISIONS = "architecture_decisions"
    CONVENTIONS = "conventions"
    ASSUMPTIONS = "assumptions"


@dataclass
class MemoryRecord:
    """
    A structured memory record.
    
    All memory is stored as normalized key-value records, NOT raw chat text.
    This enables efficient retrieval and prevents memory pollution.
    """
    scope: MemoryScope
    key: str
    value: str
    confidence: float = 1.0  # 0.0 to 1.0, used for conflict resolution
    source_message_id: Optional[str] = None  # Message that created this memory
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    ttl: Optional[int] = None  # Time-to-live in seconds (None = permanent)
    
    def to_dict(self) -> dict:
        """Convert to MongoDB document."""
        return {
            "scope": self.scope.value,
            "key": self.key,
            "value": self.value,
            "confidence": self.confidence,
            "source_message_id": self.source_message_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "ttl": self.ttl
        }
    
    @classmethod
    def from_dict(cls, doc: dict) -> "MemoryRecord":
        """Create from MongoDB document."""
        return cls(
            scope=MemoryScope(doc["scope"]),
            key=doc["key"],
            value=doc["value"],
            confidence=doc.get("confidence", 1.0),
            source_message_id=doc.get("source_message_id"),
            created_at=doc.get("created_at", datetime.utcnow()),
            updated_at=doc.get("updated_at", datetime.utcnow()),
            ttl=doc.get("ttl")
        )


@dataclass
class MemoryQuery:
    """Query parameters for memory retrieval."""
    scope: MemoryScope
    identity_key: str  # user_id, user_id+repo_id, or conversation_id
    keys: Optional[list[str]] = None  # Specific keys to fetch, None = all
    min_confidence: float = 0.0  # Minimum confidence threshold
    limit: int = 50  # Maximum records to return
