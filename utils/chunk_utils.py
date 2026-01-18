"""
Chunk Utilities
===============

Helper functions for splitting code into chunks for embedding.

This module provides utilities for breaking source code files into
smaller, semantically meaningful chunks that can be embedded for
vector similarity search.

CHUNKING STRATEGIES:
-------------------
1. Entity-Based: Split by functions/classes (best for code)
2. Line-Based: Simple sliding window (fallback)
3. Token-Based: Split by token count (for LLM context)

WHY CHUNKING MATTERS:
--------------------
- Embeddings have token limits (~8K for most models)
- Smaller chunks = more precise retrieval
- Entity boundaries = semantically meaningful chunks
- Overlap = context preservation between chunks

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional
from pydantic import BaseModel, Field
import uuid


# =============================================================================
# DATA STRUCTURES
# =============================================================================

class CodeChunk(BaseModel):
    """
    A chunk of code prepared for embedding.
    
    Attributes:
        id: Unique identifier for the chunk
        content: The actual code content
        start_line: Starting line number (1-indexed)
        end_line: Ending line number (1-indexed)
        entity_id: Optional reference to a code entity
        entity_name: Name of the entity if applicable
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    start_line: int
    end_line: int
    entity_id: Optional[str] = None
    entity_name: Optional[str] = None


# =============================================================================
# TOKEN ESTIMATION
# =============================================================================

def estimate_tokens(text: str) -> int:
    """
    Estimates token count for text.
    
    Uses approximation of ~4 characters per token for English,
    ~3 characters per token for code (more symbols).
    
    Args:
        text: The text to estimate tokens for
    
    Returns:
        Estimated token count
    """
    if not text:
        return 0
    
    # Use code-specific estimation (3 chars per token)
    return int(len(text) / 3)


def truncate_to_tokens(text: str, max_tokens: int) -> str:
    """
    Truncates text to fit within token limit.
    
    Tries to truncate at line boundaries when possible.
    
    Args:
        text: The text to truncate
        max_tokens: Maximum tokens allowed
    
    Returns:
        Truncated text
    """
    if not text:
        return text
    
    current_tokens = estimate_tokens(text)
    if current_tokens <= max_tokens:
        return text
    
    # Approximate character limit (3 chars per token for code)
    char_limit = max_tokens * 3
    
    truncated = text[:char_limit]
    
    # Try to break at a newline
    last_newline = truncated.rfind('\n')
    if last_newline > char_limit * 0.8:
        truncated = truncated[:last_newline]
    
    return truncated


# =============================================================================
# CHUNKING FUNCTIONS
# =============================================================================

def chunk_file(
    content: str,
    entities: list = None,
    max_tokens: int = 500
) -> list[CodeChunk]:
    """
    Splits file content into chunks appropriate for embedding.
    
    Strategy:
    1. If file < max_tokens, return as single chunk
    2. If file has entities, chunk by entity boundaries
    3. If entity too large, split on blank lines
    4. Add overlap between chunks for context
    
    Args:
        content: File content
        entities: Parsed entities with line numbers (optional)
        max_tokens: Maximum tokens per chunk
    
    Returns:
        List of CodeChunk objects
    """
    if not content.strip():
        return []
    
    # If file is small enough, return as single chunk
    if estimate_tokens(content) <= max_tokens:
        lines = content.count('\n') + 1
        return [CodeChunk(
            content=content,
            start_line=1,
            end_line=lines
        )]
    
    # If we have entities, chunk by entity boundaries
    if entities and len(entities) > 0:
        return chunk_by_entities(content, entities, max_tokens)
    
    # Otherwise, use line-based chunking
    return chunk_by_lines(content, max_tokens=max_tokens)


def chunk_by_lines(
    content: str,
    chunk_size: int = 50,
    overlap: int = 10,
    max_tokens: int = 500
) -> list[CodeChunk]:
    """
    Simple line-based chunking with overlap.
    
    Args:
        content: The code content to chunk
        chunk_size: Number of lines per chunk
        overlap: Number of lines to overlap between chunks
        max_tokens: Maximum tokens per chunk (adjusts chunk_size)
    
    Returns:
        List of CodeChunk objects
    """
    if not content.strip():
        return []
    
    lines = content.split('\n')
    
    # Adjust chunk size based on content density
    avg_line_tokens = estimate_tokens(content) / max(len(lines), 1)
    if avg_line_tokens > 0:
        chunk_size = min(chunk_size, int(max_tokens / avg_line_tokens))
    chunk_size = max(chunk_size, 5)  # Minimum 5 lines
    
    chunks = []
    i = 0
    
    while i < len(lines):
        end = min(i + chunk_size, len(lines))
        chunk_lines = lines[i:end]
        chunk_content = '\n'.join(chunk_lines)
        
        # Ensure we don't exceed token limit
        if estimate_tokens(chunk_content) > max_tokens:
            chunk_content = truncate_to_tokens(chunk_content, max_tokens)
        
        chunks.append(CodeChunk(
            content=chunk_content,
            start_line=i + 1,
            end_line=end
        ))
        
        # Move forward, accounting for overlap
        i = end - overlap if end < len(lines) else len(lines)
        if i <= chunks[-1].start_line - 1:
            i = end  # Prevent infinite loop
    
    return chunks


def chunk_by_entities(
    content: str,
    entities: list,
    max_tokens: int = 500
) -> list[CodeChunk]:
    """
    Chunks file by entity boundaries (functions, classes).
    Each entity becomes its own chunk.
    
    Args:
        content: The full file content
        entities: List of CodeEntity objects with start_line/end_line
        max_tokens: Maximum tokens per chunk
    
    Returns:
        List of CodeChunk objects
    """
    if not content.strip() or not entities:
        return chunk_by_lines(content, max_tokens=max_tokens)
    
    lines = content.split('\n')
    chunks = []
    covered_lines = set()
    
    # Sort entities by start line
    sorted_entities = sorted(entities, key=lambda e: getattr(e, 'start_line', 0))
    
    for entity in sorted_entities:
        start = getattr(entity, 'start_line', 0)
        end = getattr(entity, 'end_line', 0)
        entity_id = getattr(entity, 'id', None)
        entity_name = getattr(entity, 'name', None)
        
        if start <= 0 or end <= 0 or start > end:
            continue
        
        # Adjust to 0-indexed
        start_idx = max(0, start - 1)
        end_idx = min(len(lines), end)
        
        entity_lines = lines[start_idx:end_idx]
        entity_content = '\n'.join(entity_lines)
        
        # If entity is too large, split it
        if estimate_tokens(entity_content) > max_tokens:
            sub_chunks = chunk_by_lines(
                entity_content,
                max_tokens=max_tokens,
                overlap=5
            )
            for sub_chunk in sub_chunks:
                sub_chunk.start_line += start - 1
                sub_chunk.end_line += start - 1
                sub_chunk.entity_id = entity_id
                sub_chunk.entity_name = entity_name
                chunks.append(sub_chunk)
        else:
            chunks.append(CodeChunk(
                content=entity_content,
                start_line=start,
                end_line=end,
                entity_id=entity_id,
                entity_name=entity_name
            ))
        
        # Track covered lines
        covered_lines.update(range(start, end + 1))
    
    # Chunk any uncovered regions (imports, module-level code)
    uncovered_chunks = _chunk_uncovered_lines(lines, covered_lines, max_tokens)
    chunks.extend(uncovered_chunks)
    
    # Sort by start line
    chunks.sort(key=lambda c: c.start_line)
    
    return chunks


def _chunk_uncovered_lines(
    lines: list[str],
    covered: set[int],
    max_tokens: int
) -> list[CodeChunk]:
    """
    Creates chunks for lines not covered by entities.
    
    Args:
        lines: All lines in the file
        covered: Set of line numbers already covered
        max_tokens: Maximum tokens per chunk
    
    Returns:
        List of CodeChunk objects for uncovered regions
    """
    chunks = []
    current_start = None
    current_lines = []
    
    for i, line in enumerate(lines):
        line_num = i + 1
        if line_num not in covered:
            if current_start is None:
                current_start = line_num
            current_lines.append(line)
        else:
            if current_lines:
                # Create chunk for accumulated lines
                content = '\n'.join(current_lines)
                if content.strip():  # Only if non-empty
                    if estimate_tokens(content) > max_tokens:
                        # Split if too large
                        sub_chunks = chunk_by_lines(content, max_tokens=max_tokens)
                        for sub in sub_chunks:
                            sub.start_line += current_start - 1
                            sub.end_line += current_start - 1
                            chunks.append(sub)
                    else:
                        chunks.append(CodeChunk(
                            content=content,
                            start_line=current_start,
                            end_line=current_start + len(current_lines) - 1
                        ))
                current_start = None
                current_lines = []
    
    # Handle trailing uncovered lines
    if current_lines:
        content = '\n'.join(current_lines)
        if content.strip():
            chunks.append(CodeChunk(
                content=content,
                start_line=current_start,
                end_line=current_start + len(current_lines) - 1
            ))
    
    return chunks


def merge_small_chunks(
    chunks: list[CodeChunk],
    min_tokens: int = 50,
    max_tokens: int = 500
) -> list[CodeChunk]:
    """
    Merges very small chunks together for efficiency.
    
    Small chunks may not have enough context for good embeddings.
    This function combines adjacent small chunks.
    
    Args:
        chunks: List of chunks to potentially merge
        min_tokens: Minimum tokens for a chunk to stand alone
        max_tokens: Maximum tokens after merging
    
    Returns:
        List of merged chunks
    """
    if not chunks:
        return []
    
    # Sort by start line
    sorted_chunks = sorted(chunks, key=lambda c: c.start_line)
    merged = []
    current = None
    
    for chunk in sorted_chunks:
        if current is None:
            current = chunk
            continue
        
        current_tokens = estimate_tokens(current.content)
        chunk_tokens = estimate_tokens(chunk.content)
        
        # Check if we should merge
        can_merge = (
            current_tokens < min_tokens or chunk_tokens < min_tokens
        ) and (
            current_tokens + chunk_tokens <= max_tokens
        ) and (
            chunk.start_line == current.end_line + 1  # Adjacent
        )
        
        if can_merge:
            # Merge chunks
            current = CodeChunk(
                content=current.content + '\n' + chunk.content,
                start_line=current.start_line,
                end_line=chunk.end_line,
                entity_id=current.entity_id or chunk.entity_id,
                entity_name=current.entity_name or chunk.entity_name
            )
        else:
            merged.append(current)
            current = chunk
    
    if current:
        merged.append(current)
    
    return merged


def add_context(
    chunk: CodeChunk,
    full_content: str,
    context_lines: int = 5
) -> CodeChunk:
    """
    Expands a chunk to include surrounding context lines.
    
    Args:
        chunk: The chunk to expand
        full_content: Full file content
        context_lines: Number of lines to add before and after
    
    Returns:
        New chunk with expanded context
    """
    lines = full_content.split('\n')
    
    new_start = max(1, chunk.start_line - context_lines)
    new_end = min(len(lines), chunk.end_line + context_lines)
    
    new_content = '\n'.join(lines[new_start - 1:new_end])
    
    return CodeChunk(
        id=chunk.id,
        content=new_content,
        start_line=new_start,
        end_line=new_end,
        entity_id=chunk.entity_id,
        entity_name=chunk.entity_name
    )