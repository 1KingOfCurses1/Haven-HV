"""
Conversation Routes
===================

API endpoints for managing conversations and messages.

Endpoints:
    POST /api/repos/{repo_id}/conversations - Create conversation with first message
    GET /api/repos/{repo_id}/conversations - List conversations for a repo
    GET /api/conversations/{conv_id} - Get conversation with messages
    POST /api/conversations/{conv_id}/messages - Add message to conversation
    PATCH /api/conversations/{conv_id} - Update conversation title
    DELETE /api/conversations/{conv_id} - Delete conversation

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional, List
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from datetime import datetime

from storage.conversation_store import conversation_store, Conversation, Message
from api.routes_auth import get_optional_user, require_user

router = APIRouter(tags=["conversations"])


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================

class CreateConversationRequest(BaseModel):
    """Request to create a conversation with first message."""
    message: str  # The first user message


class AddMessageRequest(BaseModel):
    """Request to add a message."""
    role: str  # 'user' or 'assistant'
    content: str
    metadata: Optional[dict] = None


class UpdateConversationRequest(BaseModel):
    """Request to update conversation."""
    title: str


class MessageResponse(BaseModel):
    """Response for a message."""
    id: str
    role: str
    content: str
    metadata: dict = {}
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    """Summary response for listing conversations."""
    id: str
    repo_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    is_archived: bool = False


class ConversationDetailResponse(BaseModel):
    """Detailed response with messages."""
    id: str
    repo_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse]


class ConversationListResponse(BaseModel):
    """Response for listing conversations."""
    conversations: List[ConversationSummaryResponse]
    total: int


class CreateConversationResponse(BaseModel):
    """Response after creating a conversation."""
    id: str
    repo_id: str
    title: str
    created_at: datetime
    message: MessageResponse


# =============================================================================
# ROUTES
# =============================================================================

@router.post("/repos/{repo_id}/conversations", response_model=CreateConversationResponse)
async def create_conversation(repo_id: str, req: CreateConversationRequest, request: Request):
    """
    Create a new conversation with the first user message.
    The conversation title is auto-generated from the first message.
    """
    # Get user if authenticated (None for guests)
    user = await get_optional_user(request)
    user_id = user.id if user else None
    
    try:
        conversation, message = await conversation_store.create_conversation_with_first_message(
            repo_id=repo_id,
            user_id=user_id,
            first_message_content=req.message
        )
        
        return CreateConversationResponse(
            id=conversation.id,
            repo_id=conversation.repo_id,
            title=conversation.title,
            created_at=conversation.created_at,
            message=MessageResponse(
                id=message.id,
                role=message.role,
                content=message.content,
                metadata=message.metadata,
                created_at=message.created_at
            )
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create conversation: {str(e)}")


@router.get("/repos/{repo_id}/conversations", response_model=ConversationListResponse)
async def list_conversations(repo_id: str, request: Request):
    """
    List all conversations for a repository.
    """
    # Get user if authenticated
    user = await get_optional_user(request)
    user_id = user.id if user else None
    
    # Check if archived should be included
    include_archived = request.query_params.get("include_archived", "false").lower() == "true"
    
    conversations = await conversation_store.get_conversations_for_repo(
        repo_id=repo_id,
        user_id=user_id,
        include_archived=include_archived
    )
    
    return ConversationListResponse(
        conversations=[
            ConversationSummaryResponse(
                id=c.id,
                repo_id=c.repo_id,
                title=c.title,
                created_at=c.created_at,
                updated_at=c.updated_at,
                message_count=len(c.messages),
                is_archived=c.is_archived
            )
            for c in conversations
        ],
        total=len(conversations)
    )


@router.get("/conversations/{conv_id}", response_model=ConversationDetailResponse)
async def get_conversation(conv_id: str, request: Request):
    """
    Get a conversation with all its messages.
    """
    conversation = await conversation_store.get_conversation(conv_id, include_messages=True)
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    return ConversationDetailResponse(
        id=conversation.id,
        repo_id=conversation.repo_id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[
            MessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                metadata=m.metadata,
                created_at=m.created_at
            )
            for m in conversation.messages
        ]
    )


@router.post("/conversations/{conv_id}/messages")
async def add_message(conv_id: str, req: AddMessageRequest, request: Request):
    """
    Add a message to an existing conversation.

    If role is 'user', automatically generates an AI response.
    Returns a list of messages: [user_message, ai_response] for user messages,
    or [message] for assistant messages.
    """
    from core.orchestrator import orchestrator
    from reasoning.intent_router import (
        classify_intent, Intent,
        generate_profile_update_response,
        generate_profile_query_response,
        generate_greeting_response,
        classify_memory_intent,
        MemoryIntent,
        generate_memory_confirmation
    )
    from storage.profile_store import profile_store
    from storage.memory_store import memory_store, MemoryStore
    from models.memory import MemoryScope
    from cache.memory_cache import memory_cache
    from utils.response_utils import enforce_sentence_limit

    # Verify conversation exists
    conversation = await conversation_store.get_conversation(conv_id, include_messages=False)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Save the user's message
    user_message = await conversation_store.add_message(
        conversation_id=conv_id,
        role=req.role,
        content=req.content,
        metadata=req.metadata
    )

    # If this is a user message, generate AI response
    if req.role == "user":
        try:
            # Get user ID for profile operations
            # For authenticated users: use user.id
            # For guests: use X-Session-ID header (stable across repos)
            user = await get_optional_user(request)
            if user:
                user_id = user.id
            else:
                # Use session ID from header for guests (generated by frontend)
                session_id = request.headers.get("X-Session-ID", "")
                if not session_id:
                    # Fallback: generate from client IP + user agent for some stability
                    import hashlib
                    client_info = f"{request.client.host}:{request.headers.get('user-agent', '')}"
                    session_id = f"guest_{hashlib.md5(client_info.encode()).hexdigest()[:16]}"
                user_id = f"session_{session_id}"
            
            print(f"[CONV] User ID for profile: {user_id}")
            
            # Classify intent BEFORE calling LLM
            intent_result = classify_intent(req.content)
            print(f"[CONV] Intent: {intent_result.intent.value}, Name: {intent_result.extracted_name}, Length: {intent_result.length_constraint}")
            
            ai_response_text = None
            citations_data = []
            confidence = 1.0
            answer_id = None
            
            # Handle PROFILE_UPDATE: Save name, return short acknowledgment
            if intent_result.intent == Intent.PROFILE_UPDATE and intent_result.extracted_name:
                await profile_store.save_fact(user_id, "display_name", intent_result.extracted_name)
                # Also save to new memory_store for consistency
                await memory_store.save_memory(
                    identity_key=user_id,
                    scope=MemoryScope.USER_GLOBAL,
                    key="preferred_name",
                    value=intent_result.extracted_name,
                    confidence=1.0
                )
                memory_cache.invalidate(MemoryScope.USER_GLOBAL, user_id)
                ai_response_text = generate_profile_update_response(intent_result.extracted_name)
            
            # Handle PROFILE_QUERY: Look up name, return short answer
            elif intent_result.intent == Intent.PROFILE_QUERY:
                stored_name = await profile_store.get_display_name(user_id)
                ai_response_text = generate_profile_query_response(stored_name)
            
            # Handle GREETING: Return short greeting
            elif intent_result.intent == Intent.GREETING:
                stored_name = await profile_store.get_display_name(user_id)
                ai_response_text = generate_greeting_response(stored_name)
            
            # Check for USER_GLOBAL memory statements (school, role, preferences)
            # These are handled even if intent is REPO_QA
            else:
                memory_intent, mem_key, mem_value = classify_memory_intent(req.content)
                
                if memory_intent == MemoryIntent.USER_GLOBAL and mem_key and mem_value:
                    # Save to memory store with USER_GLOBAL scope
                    await memory_store.save_memory(
                        identity_key=user_id,
                        scope=MemoryScope.USER_GLOBAL,
                        key=mem_key,
                        value=mem_value,
                        confidence=1.0
                    )
                    # Invalidate cache
                    memory_cache.invalidate(MemoryScope.USER_GLOBAL, user_id)
                    # Return confirmation
                    ai_response_text = generate_memory_confirmation(mem_key, mem_value)
                    print(f"[CONV] Saved USER_GLOBAL memory: {mem_key} = {mem_value}")
                
                elif memory_intent == MemoryIntent.REPO_SHARED and mem_key and mem_value:
                    # Save to memory store with REPO_SHARED scope
                    identity_key = MemoryStore.build_identity_key(
                        MemoryScope.REPO_SHARED, user_id, repo_id=conversation.repo_id
                    )
                    await memory_store.save_memory(
                        identity_key=identity_key,
                        scope=MemoryScope.REPO_SHARED,
                        key=mem_key,
                        value=mem_value,
                        confidence=1.0
                    )
                    memory_cache.invalidate(MemoryScope.REPO_SHARED, identity_key)
                    ai_response_text = generate_memory_confirmation(mem_key, mem_value)
                    print(f"[CONV] Saved REPO_SHARED memory: {mem_key} = {mem_value}")
            
            # Handle REPO_QA: Normal Q&A flow with optional length constraint
            if ai_response_text is None:
                print(f"[CONV] Generating AI response for conversation {conv_id}")

                # Get conversation history for context
                full_conversation = await conversation_store.get_conversation(conv_id, include_messages=True)
                
                # Load user profile for personalization (GLOBAL across all repos)
                user_profile = await profile_store.get_all_facts(user_id)
                print(f"[CONV] User profile loaded: {user_profile}")

                # Call the AI to answer the question with user profile and depth
                answer = await orchestrator.answer_question(
                    repo_id=conversation.repo_id,
                    question=req.content,
                    summary=full_conversation.summary,
                    user_profile=user_profile,  # Pass global profile to LLM
                    response_depth=intent_result.response_depth.value  # Pass depth level
                )

                print(f"[CONV] AI response generated: {len(answer.text)} chars")
                
                ai_response_text = answer.text
                answer_id = answer.id
                confidence = answer.confidence
                
                # Apply length constraint if specified
                if intent_result.length_constraint:
                    ai_response_text = enforce_sentence_limit(ai_response_text, intent_result.length_constraint)
                    print(f"[CONV] Applied length constraint: {intent_result.length_constraint} sentences")
                elif intent_result.brevity_requested:
                    # Default to 3 sentences for brevity requests
                    ai_response_text = enforce_sentence_limit(ai_response_text, 3)
                    print(f"[CONV] Applied brevity constraint: 3 sentences")

                # Format citations for metadata
                citations_data = [
                    {
                        "file_path": c.file_path,
                        "start_line": c.start_line,
                        "end_line": c.end_line,
                        "code_snippet": c.code_snippet,
                        "explanation": c.explanation,
                        "relevance_score": c.relevance_score
                    }
                    for c in answer.citations
                ]

            # Save AI response as assistant message
            ai_message = await conversation_store.add_message(
                conversation_id=conv_id,
                role="assistant",
                content=ai_response_text,
                metadata={
                    "citations": citations_data,
                    "confidence": confidence,
                    "answer_id": answer_id,
                    "intent": intent_result.intent.value
                }
            )

            # Return both messages
            response_data = {
                "messages": [
                    MessageResponse(
                        id=user_message.id,
                        role=user_message.role,
                        content=user_message.content,
                        metadata=user_message.metadata,
                        created_at=user_message.created_at
                    ),
                    MessageResponse(
                        id=ai_message.id,
                        role=ai_message.role,
                        content=ai_message.content,
                        metadata=ai_message.metadata,
                        created_at=ai_message.created_at
                    )
                ]
            }

            # Trigger memory management in the background (only for Q&A)
            if intent_result.intent == Intent.REPO_QA:
                try:
                    from reasoning.memory_manager import memory_manager
                    import asyncio
                    asyncio.create_task(memory_manager.manage_conversation_memory(conv_id))
                except Exception as e:
                    print(f"[Memory] Background management failed: {e}")

            return response_data

        except ValueError as e:
            # Repository not ready or other validation error
            print(f"[CONV] ValueError: {e}")
            error_message = f"I can't answer that right now. {str(e)}"

            # Save error as assistant message
            error_ai_message = await conversation_store.add_message(
                conversation_id=conv_id,
                role="assistant",
                content=error_message,
                metadata={"error": str(e)}
            )

            return {
                "messages": [
                    MessageResponse(
                        id=user_message.id,
                        role=user_message.role,
                        content=user_message.content,
                        metadata=user_message.metadata,
                        created_at=user_message.created_at
                    ),
                    MessageResponse(
                        id=error_ai_message.id,
                        role=error_ai_message.role,
                        content=error_ai_message.content,
                        metadata=error_ai_message.metadata,
                        created_at=error_ai_message.created_at
                    )
                ]
            }

        except Exception as e:
            import traceback
            print(f"[CONV] Error generating AI response: {e}")
            traceback.print_exc()

            # Save generic error message
            error_message = "Sorry, I encountered an error while processing your question. Please try again."

            error_ai_message = await conversation_store.add_message(
                conversation_id=conv_id,
                role="assistant",
                content=error_message,
                metadata={"error": str(e)}
            )

            return {
                "messages": [
                    MessageResponse(
                        id=user_message.id,
                        role=user_message.role,
                        content=user_message.content,
                        metadata=user_message.metadata,
                        created_at=user_message.created_at
                    ),
                    MessageResponse(
                        id=error_ai_message.id,
                        role=error_ai_message.role,
                        content=error_ai_message.content,
                        metadata=error_ai_message.metadata,
                        created_at=error_ai_message.created_at
                    )
                ]
            }
    else:
        # For assistant messages, just return the single message
        return {
            "messages": [
                MessageResponse(
                    id=user_message.id,
                    role=user_message.role,
                    content=user_message.content,
                    metadata=user_message.metadata,
                    created_at=user_message.created_at
                )
            ]
        }


@router.patch("/conversations/{conv_id}")
async def update_conversation(conv_id: str, req: UpdateConversationRequest, request: Request):
    """
    Update conversation title.
    """
    success = await conversation_store.update_title(conv_id, req.title)
    
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    return {"success": True, "title": req.title}


class ArchiveConversationRequest(BaseModel):
    is_archived: bool


@router.patch("/conversations/{conv_id}/archive")
async def archive_conversation(conv_id: str, req: ArchiveConversationRequest, request: Request):
    """
    Archive or unarchive a conversation.
    """
    success = await conversation_store.archive_conversation(conv_id, req.is_archived)
    
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    return {"success": True, "is_archived": req.is_archived}


@router.delete("/conversations/{conv_id}")
async def delete_conversation(conv_id: str, request: Request):
    """
    Delete a conversation and all its messages.
    """
    success = await conversation_store.delete_conversation(conv_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    return {"success": True}