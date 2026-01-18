"""
Repository Models
=================

Data models for repository representation and management.

This module defines the data structures for representing GitHub
repositories in the AI Repo Tool system. These models track:

- Repository metadata (name, URL, branch)
- Processing status through the analysis pipeline
- Analysis results (file counts, languages, etc.)
- Timestamps for creation and analysis completion

Classes:
    RepoStatus: Enum tracking processing pipeline stages
    LanguageBreakdown: Statistics for a single language
    RepoMetadata: Detailed repository metadata
    Repository: Complete repository model with all fields
    RepositoryCreate: DTO for creating new repositories
    RepositoryUpdate: DTO for updating repository fields

Status Flow:
    PENDING -> CLONING -> PARSING -> ANALYZING -> READY
                                                   |
                                                   +-----> ERROR

Usage:
    from models.repository import Repository, RepositoryCreate, RepoStatus
    
    # Create a new repository request
    create_dto = RepositoryCreate(url="https://github.com/user/repo")
    
    # Full repository model
    repo = Repository(
        name="repo",
        url="https://github.com/user/repo",
        status=RepoStatus.READY,
        file_count=42,
        languages=["python", "javascript"]
    )

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class RepoStatus(str, Enum):
    """Repository processing status."""
    PENDING = "pending"
    CLONING = "cloning"
    PARSING = "parsing"
    ANALYZING = "analyzing"
    READY = "ready"
    ERROR = "error"


class LanguageBreakdown(BaseModel):
    """Language statistics for a repository."""
    language: str
    file_count: int = 0
    line_count: int = 0
    percentage: float = 0.0


class RepoMetadata(BaseModel):
    """Detailed repository metadata."""
    total_files: int = 0
    total_lines: int = 0
    languages: list[LanguageBreakdown] = Field(default_factory=list)
    framework: Optional[str] = None
    has_tests: bool = False


class Repository(BaseModel):
    """Repository model with full details."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    url: str
    default_branch: str = "main"
    status: RepoStatus = RepoStatus.PENDING
    error_message: Optional[str] = None
    local_path: str = ""
    file_count: int = 0
    line_count: int = 0
    languages: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    analyzed_at: Optional[datetime] = None

    class Config:
        use_enum_values = True


class RepositoryCreate(BaseModel):
    """DTO for creating a new repository."""
    url: str
    name: Optional[str] = None  # Will be extracted from URL if not provided
    branch: Optional[str] = None  # Will use default branch if not provided


class RepositoryUpdate(BaseModel):
    """DTO for updating repository fields."""
    status: Optional[RepoStatus] = None
    error_message: Optional[str] = None
    local_path: Optional[str] = None
    file_count: Optional[int] = None
    line_count: Optional[int] = None
    languages: Optional[list[str]] = None
    analyzed_at: Optional[datetime] = None
