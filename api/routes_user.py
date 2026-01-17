"""
User Data Routes
================

API endpoints for user-specific data (repos, conversations).

Endpoints:
    GET /api/user/repos                     - Get user's repositories
    GET /api/user/repos/:id/conversations   - Get conversations for a repo
    GET /api/user/conversations/:id         - Get conversation details

Author: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional, List
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from datetime import datetime

from storage.repo_store import list_all as list_repos, get_by_id as get_repo
from storage.conversation_store import conversation_store
from storage.question_store import question_store
from api.routes_auth import get_optional_user, require_user

router = APIRouter(prefix="/user", tags=["user"])


class RepoSummary(BaseModel):
    """Summary of a repository."""
    id: str
    name: str
    url: str
    file_count: int
    status: str
    created_at: datetime
    conversation_count: int = 0


class ConversationSummary(BaseModel):
    """Summary of a conversation."""
    id: str
    repo_id: str
    title: str
    created_at: datetime
    updated_at: datetime


class UserReposResponse(BaseModel):
    """Response for user's repositories."""
    repositories: List[RepoSummary]
    total: int


class RepoConversationsResponse(BaseModel):
    """Response for repo's conversations."""
    conversations: List[ConversationSummary]
    total: int


@router.get("/repos", response_model=UserReposResponse)
async def get_user_repos(request: Request):
    """
    Get all repositories analyzed by the current user.
    """
    user = await require_user(request)
    
    # Get user's repos using repo_store
    repos = await list_repos(user_id=user.id)
    
    # Build response with conversation counts
    repo_summaries = []
    for repo in repos:
        # Get conversations for count
        conversations = await conversation_store.get_conversations_for_repo(
            repo_id=repo.id,
            user_id=user.id,
            limit=1000
        )
        
        repo_summaries.append(RepoSummary(
            id=repo.id,
            name=repo.name,
            url=repo.url,
            file_count=repo.file_count,
            status=repo.status,
            created_at=repo.created_at,
            conversation_count=len(conversations)
        ))
    
    return UserReposResponse(
        repositories=repo_summaries,
        total=len(repo_summaries)
    )


@router.get("/repos/{repo_id}/conversations", response_model=RepoConversationsResponse)
async def get_repo_conversations(repo_id: str, request: Request):
    """
    Get all conversations for a specific repository.
    """
    user = await require_user(request)
    
    # Verify repo belongs to user
    repo = await get_repo(repo_id)
    if not repo or repo.user_id != user.id:
        # Security: Don't leak exists/not exists if it's not yours
        raise HTTPException(status_code=404, detail="Repository not found")
    
    # Get conversations using conversation_store
    conversations = await conversation_store.get_conversations_for_repo(
        repo_id=repo_id,
        user_id=user.id
    )
    
    return RepoConversationsResponse(
        conversations=[
            ConversationSummary(
                id=conv.id,
                repo_id=conv.repo_id,
                title=conv.title,
                created_at=conv.created_at,
                updated_at=conv.updated_at
            )
            for conv in conversations
        ],
        total=len(conversations)
    )


@router.get("/conversations/{conv_id}")
async def get_conversation(conv_id: str, request: Request):
    """
    Get a specific conversation with its messages.
    """
    user = await require_user(request)
    
    # Get conversation using conversation_store
    conversation = await conversation_store.get_conversation(conv_id, include_messages=False)
    
    if not conversation or conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Get history from question_store (as per original logic)
    questions = await question_store.get_questions_for_repo(
        repo_id=conversation.repo_id,
        limit=100,
        include_answers=True
    )
    
    return {
        "id": conversation.id,
        "repo_id": conversation.repo_id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": [
            {
                "id": q.id,
                "question": q.text,
                "answer": q.answer.text if q.answer else None,
                "asked_at": q.asked_at
            }
            for q in questions
        ]
    }