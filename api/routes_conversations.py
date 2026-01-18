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
    
    conversations = await conversation_store.get_conversations_for_repo(
        repo_id=repo_id,
        user_id=user_id
    )
    
    return ConversationListResponse(
        conversations=[
            ConversationSummaryResponse(
                id=c.id,
                repo_id=c.repo_id,
                title=c.title,
                created_at=c.created_at,
                updated_at=c.updated_at,
                message_count=len(c.messages)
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
            print(f"[CONV] Generating AI response for conversation {conv_id}")

            # Get conversation history for context
            full_conversation = await conversation_store.get_conversation(conv_id, include_messages=True)

            # Call the AI to answer the question
            answer = await orchestrator.answer_question(
                repo_id=conversation.repo_id,
                question=req.content,
                summary=full_conversation.summary
            )

            print(f"[CONV] AI response generated: {len(answer.text)} chars")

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
                content=answer.text,
                metadata={
                    "citations": citations_data,
                    "confidence": answer.confidence,
                    "answer_id": answer.id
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

            # Trigger memory management in the background to summarize old messages
            try:
                from reasoning.memory_manager import memory_manager
                import asyncio
                # Run in background to not block the response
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


@router.delete("/conversations/{conv_id}")
async def delete_conversation(conv_id: str, request: Request):
    """
    Delete a conversation and all its messages.
    """
    success = await conversation_store.delete_conversation(conv_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    return {"success": True}