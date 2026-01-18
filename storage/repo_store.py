"""
Repository Store
================

CRUD operations for Repository records in MongoDB.

This module provides the data access layer for repository operations,
managing the lifecycle of repository records from creation to deletion.
It handles:

- Creating new repository records when a repo is submitted for analysis
- Tracking repository processing status through the pipeline
- Updating repository metadata after analysis completes
- Retrieving repositories by ID or URL
- Deleting repositories and cascading to related data

Key Functions:
    create(repo): Create new repository record
    get_by_id(repo_id): Retrieve repository by ID
    get_by_url(url): Check if repository already exists
    list_all(limit, offset): Get paginated list of repositories
    update(repo_id, data): Update repository fields
    update_status(repo_id, status): Update processing status
    delete(repo_id): Delete repository and related data

Status Lifecycle:
    PENDING -> CLONING -> PARSING -> ANALYZING -> READY
                                                   |
                                                   v
                                                 ERROR

Usage:
    from storage.repo_store import create, get_by_id, update_status
    from models.repository import RepositoryCreate, RepoStatus
    
    repo = await create(RepositoryCreate(url="https://github.com/user/repo"))
    await update_status(repo.id, RepoStatus.CLONING)

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional
from datetime import datetime
import uuid

from storage.mongodb import get_collection
from models.repository import Repository, RepositoryCreate, RepositoryUpdate, RepoStatus


def _doc_to_model(doc: dict) -> Repository:
    """Convert MongoDB document to Pydantic model."""
    languages = doc.get("languages", [])
    # Handle legacy JSON string format
    if isinstance(languages, str):
        import json
        languages = json.loads(languages) if languages else []
    
    return Repository(
        id=doc["_id"],
        name=doc["name"],
        url=doc["url"],
        default_branch=doc.get("default_branch", "main"),
        status=RepoStatus(doc.get("status", "pending")),
        error_message=doc.get("error_message"),
        local_path=doc.get("local_path", ""),
        file_count=doc.get("file_count", 0),
        line_count=doc.get("line_count", 0),
        languages=languages,
        created_at=doc.get("created_at"),
        analyzed_at=doc.get("analyzed_at")
    )


async def create(repo: RepositoryCreate, user_id: Optional[str] = None) -> Repository:
    """
    Creates a new repository record.
    Sets initial status to 'pending'.
    
    Args:
        repo: Repository creation data
        user_id: ID of the owner user (None for guest repos)
    
    Returns:
        Created Repository object
    """
    repos = get_collection("repositories")
    repo_id = str(uuid.uuid4())
    
    # Extract name from URL if not provided
    name = repo.name
    if not name:
        # Extract from GitHub URL: https://github.com/user/repo -> repo
        parts = repo.url.rstrip("/").split("/")
        name = parts[-1] if parts else "unknown"

    repo_doc = {
        "_id": repo_id,
        "name": name,
        "url": repo.url,
        "default_branch": repo.branch or "main",
        "status": "pending",
        "user_id": user_id,  # SECURITY: Associate with owner
        "error_message": None,
        "local_path": "",
        "file_count": 0,
        "line_count": 0,
        "languages": [],
        "created_at": datetime.utcnow(),
        "analyzed_at": None
    }

    await repos.insert_one(repo_doc)
    return _doc_to_model(repo_doc)


async def get_by_id(repo_id: str) -> Optional[Repository]:
    """
    Returns repository by ID, or None if not found.
    """
    repos = get_collection("repositories")
    doc = await repos.find_one({"_id": repo_id})
    return _doc_to_model(doc) if doc else None


async def get_by_url(url: str, user_id: Optional[str] = None) -> Optional[Repository]:
    """
    Returns repository by GitHub URL for a specific user.
    
    With the composite unique constraint (user_id, url), we need to filter
    by both url AND user_id to find the correct repo record.
    
    Args:
        url: GitHub repository URL
        user_id: Owner user ID (None for guest repos)
    
    Returns:
        Repository if found, None otherwise
    """
    repos = get_collection("repositories")
    
    query = {"url": url}
    if user_id is not None:
        query["user_id"] = user_id
    else:
        query["user_id"] = None
    
    doc = await repos.find_one(query)
    return _doc_to_model(doc) if doc else None


async def list_all(limit: int = 100, offset: int = 0, user_id: Optional[str] = None) -> list[Repository]:
    """
    Returns paginated list of repositories.
    
    SECURITY: When user_id is provided, only returns repos owned by that user.
    When user_id is None, returns an empty list (no repos visible without auth).
    
    Args:
        limit: Max repos to return
        offset: Pagination offset
        user_id: Filter by owner user ID
    
    Returns:
        List of Repository objects
    """
    # Guests can see repos with user_id=None
    repos = get_collection("repositories")
    
    cursor = repos.find({"user_id": user_id}).sort("created_at", -1).skip(offset).limit(limit)
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_model(doc))
    
    return results


async def update(repo_id: str, data: RepositoryUpdate) -> Optional[Repository]:
    """
    Updates repository fields.
    """
    repos = get_collection("repositories")
    
    # Check if exists
    doc = await repos.find_one({"_id": repo_id})
    if not doc:
        return None

    update_data = data.model_dump(exclude_unset=True)
    
    # Process special fields
    if "status" in update_data and update_data["status"] is not None:
        status_val = update_data["status"]
        update_data["status"] = status_val.value if hasattr(status_val, "value") else status_val
    
    if update_data:
        await repos.update_one(
            {"_id": repo_id},
            {"$set": update_data}
        )
    
    # Fetch updated document
    doc = await repos.find_one({"_id": repo_id})
    return _doc_to_model(doc) if doc else None


async def update_status(repo_id: str, status: RepoStatus, error_message: Optional[str] = None) -> Optional[Repository]:
    """
    Updates only the status field. Common operation during processing.
    """
    repos = get_collection("repositories")
    
    # Check if exists
    doc = await repos.find_one({"_id": repo_id})
    if not doc:
        return None

    update_fields = {"status": status.value}
    
    if error_message is not None:
        update_fields["error_message"] = error_message
    
    if status == RepoStatus.READY:
        update_fields["analyzed_at"] = datetime.utcnow()

    await repos.update_one(
        {"_id": repo_id},
        {"$set": update_fields}
    )
    
    # Fetch updated document
    doc = await repos.find_one({"_id": repo_id})
    return _doc_to_model(doc) if doc else None


async def delete(repo_id: str) -> bool:
    """
    Deletes repository and all associated data (cascade).
    Returns True if deleted, False if not found.
    """
    repos = get_collection("repositories")
    
    result = await repos.delete_one({"_id": repo_id})
    
    if result.deleted_count > 0:
        # Cascade delete related data
        files = get_collection("files")
        await files.delete_many({"repo_id": repo_id})
        
        entities = get_collection("code_entities")
        await entities.delete_many({"repo_id": repo_id})
        
        conversations = get_collection("conversations")
        conv_cursor = conversations.find({"repo_id": repo_id}, {"_id": 1})
        conv_ids = [doc["_id"] async for doc in conv_cursor]
        
        if conv_ids:
            messages = get_collection("messages")
            await messages.delete_many({"conversation_id": {"$in": conv_ids}})
        
        await conversations.delete_many({"repo_id": repo_id})
        
        questions = get_collection("questions")
        await questions.delete_many({"repo_id": repo_id})
        
        graphs = get_collection("graphs")
        await graphs.delete_many({"repo_id": repo_id})
        
        return True
    
    return False