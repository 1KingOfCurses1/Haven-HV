
"""
Memory Manager
==============

Manages conversation memory by summarizing old messages and cleaning up the database.
This implements a "sliding window with summary" strategy to keep context high and storage low.

Author: Aryan Verma, Shan Truong, Jerry Wu
Last Edited: 2026-01-17
"""

from typing import List
from datetime import datetime
from storage.conversation_store import conversation_store, Message, Conversation
from storage.mongodb import get_collection
from ai.llm_client import llm_client

class MemoryManager:
    """Manages chat memory through summarization and deletion."""
    
    def __init__(self, max_messages: int = 10, keep_recent: int = 4):
        self.max_messages = max_messages
        self.keep_recent = keep_recent

    async def manage_conversation_memory(self, conversation_id: str) -> bool:
        """
        Checks if conversation needs summarization and performs it.
        Deletes older messages to save storage as requested by user.
        """
        # Get full conversation with messages
        conv = await conversation_store.get_conversation(conversation_id, include_messages=True)
        if not conv or len(conv.messages) <= self.max_messages:
            return False
            
        print(f"[Memory] Managing memory for conversation {conversation_id} ({len(conv.messages)} messages)")
        
        # Sort messages by date to be sure
        sorted_msgs = sorted(conv.messages, key=lambda m: m.created_at)
        
        # Messages to summarize: all except the keep_recent most recent ones
        to_summarize = sorted_msgs[:-self.keep_recent]
        recent_msgs = sorted_msgs[-self.keep_recent:]
        
        # Format conversation for summarizer
        conv_text = ""
        for msg in to_summarize:
            role = "User" if msg.role == "user" else "Assistant"
            conv_text += f"{role}: {msg.content}\n\n"
        
        # Include previous summary in the new one if it exists
        if conv.summary:
            conv_text = f"PREVIOUS SUMMARY:\n{conv.summary}\n\nNEW MESSAGES:\n{conv_text}"
            
        # Call LLM to summarize
        new_summary = await llm_client.summarize(conv_text)
        
        # Update conversation document with new summary
        conversations = get_collection("conversations")
        await conversations.update_one(
            {"_id": conversation_id},
            {"$set": {"summary": new_summary, "updated_at": datetime.utcnow()}}
        )
        
        # Delete the older messages from the database to save space
        message_ids_to_delete = [msg.id for msg in to_summarize]
        messages_collection = get_collection("messages")
        result = await messages_collection.delete_many({"_id": {"$in": message_ids_to_delete}})
        
        print(f"[Memory] Summarization complete. Deleted {result.deleted_count} old messages.")
        return True

# Singleton instance
memory_manager = MemoryManager()
