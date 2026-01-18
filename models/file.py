"""
File Models
===========

Data models for file representation and code entity extraction.

This module defines the core data structures used throughout the codebase
for representing files, code entities (functions, classes, methods), and
import statements. These models are used by:

- File Scanner: Creates FileNode objects when scanning repositories
- Parser: Creates CodeEntity and Import objects during AST parsing
- Storage: Persists these models to the database
- Graph Builder: Uses these models to build dependency graphs

Classes:
    EntityType: Enum for categorizing code entities
    Parameter: Represents function/method parameters
    FileNode: Represents a source file in the repository
    CodeEntity: Represents a function, class, method, etc.
    Import: Represents an import statement
    ParseError: Represents a parsing error
    ParseResult: Container for parsing results

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class EntityType(str, Enum):
    """Types of code entities that can be extracted."""
    FUNCTION = "function"
    CLASS = "class"
    METHOD = "method"
    INTERFACE = "interface"
    TYPE = "type"
    ENUM = "enum"
    VARIABLE = "variable"


class Parameter(BaseModel):
    """Function/method parameter."""
    name: str
    type: Optional[str] = None
    default_value: Optional[str] = None
    is_optional: bool = False


class FileNode(BaseModel):
    """Represents a file in the repository."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    repo_id: str
    path: str  # Relative path from repo root
    name: str  # Filename
    extension: str  # e.g., ".py"
    language: str  # e.g., "python"
    content: str = ""
    line_count: int = 0
    hash: str = ""  # SHA256 for caching/change detection


class CodeEntity(BaseModel):
    """Represents a function, class, method, etc. in the codebase."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_id: str
    name: str
    type: EntityType
    start_line: int
    end_line: int
    signature: str  # e.g., "async def fetch_user(id: str) -> User"
    docstring: Optional[str] = None
    exported: bool = False
    parameters: list[Parameter] = Field(default_factory=list)
    return_type: Optional[str] = None


class Import(BaseModel):
    """Represents an import statement."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_id: str
    source: str  # Import path, e.g., './utils' or 'lodash'
    is_relative: bool = False
    is_external: bool = False  # From node_modules/external package
    imported_names: list[str] = Field(default_factory=list)
    line: int = 0


class ParseError(BaseModel):
    """Represents a parsing error."""
    line: int
    column: int = 0
    message: str


class ParseResult(BaseModel):
    """Result of parsing a file."""
    file_id: str
    entities: list[CodeEntity] = Field(default_factory=list)
    imports: list[Import] = Field(default_factory=list)
    errors: list[ParseError] = Field(default_factory=list)