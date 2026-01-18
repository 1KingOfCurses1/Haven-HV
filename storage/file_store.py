"""
File Store
==========

CRUD operations for FileNode, CodeEntity, and Import records.

This module provides the data access layer for file-related operations,
bridging between Pydantic models and MongoDB. It handles:

- Bulk file creation after repository scanning
- File retrieval by ID, path, or repository
- File search with wildcard support
- Code entity (function, class) operations
- Import statement operations

Key Functions:
    create_files(files): Bulk insert file records
    get_file_by_id(file_id): Retrieve single file by ID
    get_files_by_repo(repo_id): Get all files in a repository
    get_file_by_path(repo_id, path): Find file by relative path
    search_files(repo_id, query): Search files with wildcards
    create_entities(entities): Bulk insert code entities
    get_entities_by_file(file_id): Get all entities in a file
    create_imports(imports): Bulk insert import records

Classes:
    FileStore: Class-based interface for file operations (singleton)

Usage:
    from storage.file_store import file_store
    
    files = await file_store.get_files_for_repo("repo-123")
    content = await file_store.get_file_content("file-456")

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import re
from typing import Optional

from storage.mongodb import get_collection
from models.file import FileNode, CodeEntity, Import, EntityType, Parameter


def _doc_to_file(doc: dict) -> FileNode:
    """Convert MongoDB document to FileNode Pydantic model."""
    return FileNode(
        id=doc["_id"],
        repo_id=doc["repo_id"],
        path=doc["path"],
        name=doc["name"],
        extension=doc.get("extension", ""),
        language=doc.get("language", "unknown"),
        content=doc.get("content", ""),
        line_count=doc.get("line_count", 0),
        hash=doc.get("hash", "")
    )


def _doc_to_entity(doc: dict) -> CodeEntity:
    """Convert MongoDB document to CodeEntity Pydantic model."""
    params_data = doc.get("parameters", [])
    parameters = [Parameter(**p) if isinstance(p, dict) else p for p in params_data]

    return CodeEntity(
        id=doc["_id"],
        file_id=doc["file_id"],
        name=doc["name"],
        type=EntityType(doc["type"]),
        start_line=doc["start_line"],
        end_line=doc["end_line"],
        signature=doc.get("signature", ""),
        docstring=doc.get("docstring"),
        exported=doc.get("exported", False),
        parameters=parameters,
        return_type=doc.get("return_type")
    )


def _doc_to_import(doc: dict) -> Import:
    """Convert MongoDB document to Import Pydantic model."""
    return Import(
        id=doc["_id"],
        file_id=doc["file_id"],
        source=doc["source"],
        is_relative=doc.get("is_relative", False),
        is_external=doc.get("is_external", False),
        imported_names=doc.get("imported_names", []),
        line=doc.get("line", 0)
    )


# ============== File Operations ==============

async def create_files(files: list[FileNode]) -> None:
    """
    Bulk inserts file records. Used after scanning repo.
    """
    if not files:
        return

    files_collection = get_collection("files")
    
    docs = []
    for file in files:
        docs.append({
            "_id": file.id,
            "repo_id": file.repo_id,
            "path": file.path,
            "name": file.name,
            "extension": file.extension,
            "language": file.language,
            "content": file.content,
            "line_count": file.line_count,
            "hash": file.hash
        })
    
    if docs:
        await files_collection.insert_many(docs)


async def get_file_by_id(file_id: str) -> Optional[FileNode]:
    """
    Returns single file by ID.
    """
    files = get_collection("files")
    doc = await files.find_one({"_id": file_id})
    return _doc_to_file(doc) if doc else None


async def get_files_by_repo(repo_id: str) -> list[FileNode]:
    """
    Returns all files for a repository.
    """
    files = get_collection("files")
    cursor = files.find({"repo_id": repo_id})
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_file(doc))
    
    return results


async def get_file_by_path(repo_id: str, path: str) -> Optional[FileNode]:
    """
    Returns file by its relative path within repo.
    """
    files = get_collection("files")
    doc = await files.find_one({
        "repo_id": repo_id,
        "path": path
    })
    return _doc_to_file(doc) if doc else None


async def search_files(repo_id: str, query: str) -> list[FileNode]:
    """
    Searches files by path or name. Supports wildcards.
    """
    # Convert wildcard to regex pattern
    pattern = query.replace("*", ".*").replace("?", ".")
    if not pattern.startswith(".*"):
        pattern = f".*{pattern}.*"
    
    files = get_collection("files")
    cursor = files.find({
        "repo_id": repo_id,
        "path": {"$regex": pattern, "$options": "i"}
    })
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_file(doc))
    
    return results


async def delete_files_by_repo(repo_id: str) -> int:
    """
    Deletes all files for a repository. Returns count deleted.
    """
    files = get_collection("files")
    result = await files.delete_many({"repo_id": repo_id})
    return result.deleted_count


# ============== Entity Operations ==============

async def create_entities(entities: list[CodeEntity]) -> None:
    """
    Bulk inserts code entity records.
    """
    if not entities:
        return

    entities_collection = get_collection("code_entities")
    
    docs = []
    for entity in entities:
        params_data = [p.model_dump() for p in entity.parameters]
        docs.append({
            "_id": entity.id,
            "file_id": entity.file_id,
            "repo_id": entity.file_id.split("-")[0] if "-" in entity.file_id else "",  # For querying
            "name": entity.name,
            "type": entity.type.value,
            "start_line": entity.start_line,
            "end_line": entity.end_line,
            "signature": entity.signature,
            "docstring": entity.docstring,
            "exported": entity.exported,
            "parameters": params_data,
            "return_type": entity.return_type
        })
    
    if docs:
        await entities_collection.insert_many(docs)


async def get_entities_by_file(file_id: str) -> list[CodeEntity]:
    """
    Returns all entities in a file.
    """
    entities = get_collection("code_entities")
    cursor = entities.find({"file_id": file_id})
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_entity(doc))
    
    return results


async def get_entities_by_repo(repo_id: str) -> list[CodeEntity]:
    """
    Returns all entities in a repository.
    """
    # First get all file IDs for the repo
    files = get_collection("files")
    file_cursor = files.find({"repo_id": repo_id}, {"_id": 1})
    file_ids = [doc["_id"] async for doc in file_cursor]
    
    if not file_ids:
        return []
    
    entities = get_collection("code_entities")
    cursor = entities.find({"file_id": {"$in": file_ids}})
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_entity(doc))
    
    return results


async def search_entities(repo_id: str, name: str) -> list[CodeEntity]:
    """
    Searches entities by name. Supports partial match.
    """
    # First get all file IDs for the repo
    files = get_collection("files")
    file_cursor = files.find({"repo_id": repo_id}, {"_id": 1})
    file_ids = [doc["_id"] async for doc in file_cursor]
    
    if not file_ids:
        return []
    
    entities = get_collection("code_entities")
    cursor = entities.find({
        "file_id": {"$in": file_ids},
        "name": {"$regex": name, "$options": "i"}
    })
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_entity(doc))
    
    return results


async def get_entities_by_type(repo_id: str, entity_type: str) -> list[CodeEntity]:
    """
    Returns all entities of a specific type (function, class, etc).
    """
    # First get all file IDs for the repo
    files = get_collection("files")
    file_cursor = files.find({"repo_id": repo_id}, {"_id": 1})
    file_ids = [doc["_id"] async for doc in file_cursor]
    
    if not file_ids:
        return []
    
    entities = get_collection("code_entities")
    cursor = entities.find({
        "file_id": {"$in": file_ids},
        "type": entity_type
    })
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_entity(doc))
    
    return results


# ============== Import Operations ==============

async def create_imports(imports: list[Import]) -> None:
    """
    Bulk inserts import records.
    """
    if not imports:
        return

    imports_collection = get_collection("imports")
    
    docs = []
    for imp in imports:
        docs.append({
            "_id": imp.id,
            "file_id": imp.file_id,
            "source": imp.source,
            "is_relative": imp.is_relative,
            "is_external": imp.is_external,
            "imported_names": imp.imported_names,
            "line": imp.line
        })
    
    if docs:
        await imports_collection.insert_many(docs)


async def get_imports_by_file(file_id: str) -> list[Import]:
    """
    Returns all imports in a file.
    """
    imports = get_collection("imports")
    cursor = imports.find({"file_id": file_id})
    
    results = []
    async for doc in cursor:
        results.append(_doc_to_import(doc))
    
    return results


# ============== FileStore Class ==============

class FileStore:
    """
    Class-based interface for file operations.
    Provides methods used by other modules.
    """
    
    async def get_files_for_repo(self, repo_id: str) -> list[FileNode]:
        """Returns all files for a repository."""
        return await get_files_by_repo(repo_id)
    
    async def get_file_content(self, file_id: str) -> Optional[str]:
        """Returns just the content of a file by ID."""
        file = await get_file_by_id(file_id)
        return file.content if file else None
    
    async def get_file(self, file_id: str) -> Optional[FileNode]:
        """Returns a file by ID."""
        return await get_file_by_id(file_id)
    
    async def get_file_by_path(self, repo_id: str, path: str) -> Optional[FileNode]:
        """Returns file by its relative path within repo."""
        return await get_file_by_path(repo_id, path)
    
    async def search_files(self, repo_id: str, query: str) -> list[FileNode]:
        """Searches files by path or name."""
        return await search_files(repo_id, query)
    
    async def get_entities_for_file(self, file_id: str) -> list[CodeEntity]:
        """Returns all entities in a file."""
        return await get_entities_by_file(file_id)
    
    async def get_entities_for_repo(self, repo_id: str) -> list[CodeEntity]:
        """Returns all entities in a repository."""
        return await get_entities_by_repo(repo_id)


# Singleton instance
file_store = FileStore()