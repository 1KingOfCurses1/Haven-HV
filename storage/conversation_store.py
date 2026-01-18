"""
Conversation Data Store
=======================

Persistence layer for interactive chat sessions and message history.

This module manages the storage and retrieval of conversational data,
enabling users to maintain context across multiple interactions with
their repositories. It handles both high-level conversation metadata
and individual message granularities.

KEY FEATURES:
-------------
1. SESSION MANAGEMENT: Create, retrieve, and delete chat sessions.
2. MESSAGE HISTORY: Append-only storage for user and assistant messages.
3. TITLE AUTO-GENERATION: Intelligent summarization of the first message.
4. METADATA SUPPORT: Persisting citations and intent data within message blobs.
5. USER ASSOCIATION: Linking conversations to authenticated users or guests.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import uuid
from datetime import datetime
from typing import Optional, List
from dataclasses import dataclass, field

from storage.mongodb import get_collection


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class Message:
    """Represents a chat message."""
    id: str
    conversation_id: str
    role: str  # 'user' or 'assistant'
    content: str
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Conversation:
    """Represents a conversation."""
    id: str
    repo_id: str
    user_id: Optional[str]
    title: str
    created_at: datetime
    updated_at: datetime
    summary: str = ""
    is_archived: bool = False
    messages: List[Message] = field(default_factory=list)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _doc_to_message(doc: dict) -> Message:
    """Convert MongoDB document to Message dataclass."""
    return Message(
        id=doc["_id"],
        conversation_id=doc["conversation_id"],
        role=doc["role"],
        content=doc["content"],
        metadata=doc.get("metadata", {}),
        created_at=doc.get("created_at", datetime.utcnow())
    )


def _doc_to_conversation(doc: dict, messages: List[Message] = None) -> Conversation:
    """Convert MongoDB document to Conversation dataclass."""
    return Conversation(
        id=doc["_id"],
        repo_id=doc["repo_id"],
        user_id=doc.get("user_id"),
        title=doc.get("title", "New Conversation"),
        created_at=doc.get("created_at", datetime.utcnow()),
        updated_at=doc.get("updated_at", datetime.utcnow()),
        summary=doc.get("summary", ""),
        is_archived=doc.get("is_archived", False),
        messages=messages or []
    )


def generate_title_from_message(content: str, max_length: int = 50) -> str:
    """Generate a conversation title from the first message."""
    # Clean up the content
    title = content.strip()
    
    # Take first line if multi-line
    title = title.split('\n')[0]
    
    # Truncate if too long
    if len(title) > max_length:
        title = title[:max_length - 3] + "..."
    
    return title if title else "New Conversation"


# =============================================================================
# CONVERSATION STORE CLASS
# =============================================================================

class ConversationStore:
    """Manages persistence of conversations and messages."""
    
    async def create_conversation(
        self,
        repo_id: str,
        user_id: Optional[str] = None,
        title: str = "New Conversation"
    ) -> Conversation:
        """
        Creates a new conversation.
        
        Args:
            repo_id: The repository ID
            user_id: Optional user ID (None for guests)
            title: Initial title
        
        Returns:
            Created Conversation object
        """
        conversations = get_collection("conversations")
        
        conv_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        conv_doc = {
            "_id": conv_id,
            "repo_id": repo_id,
            "user_id": user_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "summary": "",
            "is_archived": False
        }
        
        await conversations.insert_one(conv_doc)
        
        return Conversation(
            id=conv_id,
            repo_id=repo_id,
            user_id=user_id,
            title=title,
            created_at=now,
            updated_at=now,
            summary="",
            is_archived=False,
            messages=[]
        )
    
    async def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None
    ) -> Message:
        """
        Adds a message to a conversation.
        
        Args:
            conversation_id: The conversation ID
            role: 'user' or 'assistant'
            content: The message content
            metadata: Optional metadata (citations, confidence, etc.)
        
        Returns:
            Created Message object
        """
        messages = get_collection("messages")
        conversations = get_collection("conversations")
        
        msg_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        msg_doc = {
            "_id": msg_id,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": now
        }
        
        await messages.insert_one(msg_doc)
        
        # Update conversation's updated_at
        await conversations.update_one(
            {"_id": conversation_id},
            {"$set": {"updated_at": now}}
        )
        
        return Message(
            id=msg_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            metadata=metadata or {},
            created_at=now
        )
    
    async def get_conversation(
        self,
        conversation_id: str,
        include_messages: bool = True
    ) -> Optional[Conversation]:
        """
        Gets a conversation by ID.
        
        Args:
            conversation_id: The conversation ID
            include_messages: Whether to include messages
        
        Returns:
            Conversation object or None
        """
        conversations = get_collection("conversations")
        
        doc = await conversations.find_one({"_id": conversation_id})
        if not doc:
            return None
        
        msg_list = []
        if include_messages:
            messages = get_collection("messages")
            cursor = messages.find(
                {"conversation_id": conversation_id}
            ).sort("created_at", 1)
            
            async for msg_doc in cursor:
                msg_list.append(_doc_to_message(msg_doc))
        
        return _doc_to_conversation(doc, msg_list)
    
    async def get_conversations_for_repo(
        self,
        repo_id: str,
        user_id: Optional[str] = None,
        include_archived: bool = False,
        limit: int = 50
    ) -> List[Conversation]:
        """
        Gets all conversations for a repository.
        
        Args:
            repo_id: The repository ID
            user_id: Optional user ID to filter by
            include_archived: Whether to include archived conversations
            limit: Maximum number to return
        
        Returns:
            List of Conversation objects (without messages)
        """
        conversations = get_collection("conversations")
        
        query = {"repo_id": repo_id}
        if user_id:
            query["user_id"] = user_id
        
        if not include_archived:
            query["is_archived"] = {"$ne": True}
        
        cursor = conversations.find(query).sort("updated_at", -1).limit(limit)
        
        results = []
        async for doc in cursor:
            results.append(_doc_to_conversation(doc))
        
        return results
    
    async def update_title(self, conversation_id: str, title: str) -> bool:
        """
        Updates the title of a conversation.
        
        Args:
            conversation_id: The conversation ID
            title: New title
        
        Returns:
            True if updated, False if not found
        """
        conversations = get_collection("conversations")
        
        result = await conversations.update_one(
            {"_id": conversation_id},
            {"$set": {"title": title, "updated_at": datetime.utcnow()}}
        )
        
        return result.modified_count > 0

    async def archive_conversation(self, conversation_id: str, is_archived: bool = True) -> bool:
        """
        Archives or unarchives a conversation.
        
        Args:
            conversation_id: The conversation ID
            is_archived: Whether to archive (True) or unarchive (False)
        
        Returns:
            True if updated, False if not found
        """
        conversations = get_collection("conversations")
        
        result = await conversations.update_one(
            {"_id": conversation_id},
            {"$set": {"is_archived": is_archived, "updated_at": datetime.utcnow()}}
        )
        
        return result.modified_count > 0
    
    async def delete_conversation(self, conversation_id: str) -> bool:
        """
        Deletes a conversation and all its messages.
        
        Args:
            conversation_id: The conversation ID
        
        Returns:
            True if deleted, False if not found
        """
        conversations = get_collection("conversations")
        messages = get_collection("messages")
        
        # Delete the conversation
        result = await conversations.delete_one({"_id": conversation_id})
        
        if result.deleted_count > 0:
            # Delete all messages
            await messages.delete_many({"conversation_id": conversation_id})
            return True
        
        return False
    
    async def create_conversation_with_first_message(
        self,
        repo_id: str,
        user_id: Optional[str],
        first_message_content: str
    ) -> tuple[Conversation, Message]:
        """
        Creates a conversation and adds the first user message.
        Title is auto-generated from the message content.
        
        Args:
            repo_id: The repository ID
            user_id: Optional user ID
            first_message_content: The first user message
        
        Returns:
            Tuple of (Conversation, Message)
        """
        # Generate title from first message
        title = generate_title_from_message(first_message_content)
        
        # Create conversation
        conversation = await self.create_conversation(repo_id, user_id, title)
        
        # Add the first message
        message = await self.add_message(
            conversation.id,
            role="user",
            content=first_message_content
        )
        
        conversation.messages = [message]
        return conversation, message


# Singleton instance
conversation_store = ConversationStore()
