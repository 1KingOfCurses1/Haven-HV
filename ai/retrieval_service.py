"""
Retrieval Service
=================

Retrieves relevant code chunks for a given query using vector similarity search.

FUNCTIONALITY:
- Embed query text
- Search vector store for similar chunks
- Re-rank results for relevance
- Combine with structural search (graph-based)
- Deduplicate overlapping chunks

SEARCH STRATEGY:
1. Embed query
2. Vector similarity search (top_k * 2)
3. If query contains entity name, also do name search
4. Combine results
5. Re-rank using cross-encoder (optional)
6. Deduplicate
7. Expand context
8. Return top_k

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from dataclasses import dataclass, field
from typing import Optional
import re

from models.question import RetrievedChunk
from ai.embedding_service import embedding_service
from storage.vector_store import vector_store
from storage.file_store import file_store
from core.config import config


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class RetrievalOptions:
    """Options for retrieval."""
    top_k: int = 10
    min_score: float = 0.3
    file_filter: list[str] = field(default_factory=list)  # Only search these files
    entity_types: list[str] = field(default_factory=list)  # Only return functions, classes, etc.
    include_context: bool = True  # Include surrounding code
    context_lines: int = 5  # Lines of context to include
    rerank: bool = True  # Whether to rerank results
    combine_structural: bool = True  # Combine with graph-based search


# =============================================================================
# RETRIEVAL SERVICE
# =============================================================================

class RetrievalService:
    """
    Service for retrieving relevant code chunks.
    
    Combines vector similarity search with structural/graph-based
    retrieval for comprehensive code understanding.
    """
    
    def __init__(self):
        self._embedding_service = embedding_service
        self._vector_store = vector_store
    
    async def retrieve(
        self,
        repo_id: str,
        query: str,
        options: Optional[RetrievalOptions] = None
    ) -> list[RetrievedChunk]:
        """
        Main entry point. Returns ranked list of relevant code chunks.
        
        Args:
            repo_id: Repository to search in
            query: Natural language query or code snippet
            options: Retrieval options
        
        Returns:
            List of RetrievedChunk objects sorted by relevance
        """
        options = options or RetrievalOptions()
        
        # Step 1: Embed the query
        query_embedding = await self._embedding_service.embed_text(query)
        
        # Step 2: Vector similarity search (get extra for filtering/reranking)
        initial_k = options.top_k * 2
        vector_results = await self.retrieve_by_similarity(
            repo_id, query_embedding, initial_k, options
        )
        
        # Step 3: Check if query contains entity names for name search
        name_results = []
        entity_names = self._extract_entity_names(query)
        if entity_names:
            for name in entity_names[:3]:  # Limit to avoid too many searches
                name_chunks = await self.retrieve_by_name(repo_id, name)
                name_results.extend(name_chunks)
        
        # Step 4: Combine results
        all_chunks = vector_results + name_results
        
        # Step 5: Deduplicate
        unique_chunks = self.deduplicate(all_chunks)
        
        # Step 6: Rerank if enabled
        if options.rerank and unique_chunks:
            unique_chunks = self.rerank(unique_chunks, query)
        
        # Step 7: Filter by minimum score
        filtered_chunks = [
            c for c in unique_chunks
            if c.score >= options.min_score
        ]
        
        # Step 8: Expand context if enabled
        if options.include_context:
            filtered_chunks = await self._expand_all_contexts(
                filtered_chunks, repo_id, options.context_lines
            )
        
        # Step 9: Return top_k
        return filtered_chunks[:options.top_k]
    
    async def retrieve_by_similarity(
        self,
        repo_id: str,
        query_embedding: list[float],
        top_k: int,
        options: Optional[RetrievalOptions] = None
    ) -> list[RetrievedChunk]:
        """
        Pure vector similarity search. Fast but may miss structural relevance.
        
        Args:
            repo_id: Repository to search in
            query_embedding: The embedded query vector
            top_k: Number of results to return
        
        Returns:
            List of RetrievedChunk objects
        """
        options = options or RetrievalOptions()
        
        # Build filter
        filter_dict = {"repo_id": repo_id}
        
        if options.entity_types:
            # ChromaDB supports $in operator
            filter_dict["entity_type"] = {"$in": options.entity_types}
        
        # Query vector store
        results = await self._vector_store.query(
            vector=query_embedding,
            top_k=top_k,
            filter=filter_dict
        )
        
        # Convert to RetrievedChunk objects
        chunks = []
        for result in results:
            metadata = result.metadata
            
            # Apply file filter if specified
            if options.file_filter:
                file_path = metadata.get("file_path", "")
                if not any(pattern in file_path for pattern in options.file_filter):
                    continue
            
            chunk = RetrievedChunk(
                id=result.id,
                file_id=metadata.get("file_id", ""),
                file_path=metadata.get("file_path", ""),
                content=metadata.get("content", ""),
                start_line=metadata.get("start_line", 0),
                end_line=metadata.get("end_line", 0),
                score=result.score,
                entity_id=metadata.get("entity_id"),
                entity_name=metadata.get("entity_name")
            )
            chunks.append(chunk)
        
        return chunks
    
    async def retrieve_by_name(
        self,
        repo_id: str,
        entity_name: str
    ) -> list[RetrievedChunk]:
        """
        Searches for entities by name (exact or fuzzy match).
        Good for "where is X defined" queries.
        
        Args:
            repo_id: Repository to search in
            entity_name: Name of the entity to find
        
        Returns:
            List of RetrievedChunk objects matching the name
        """
        # Query vector store with entity_name filter
        # First, embed the entity name for similarity search
        name_embedding = await self._embedding_service.embed_text(entity_name)
        
        results = await self._vector_store.query(
            vector=name_embedding,
            top_k=10,
            filter={"repo_id": repo_id}
        )
        
        # Filter results to those that actually contain the entity name
        chunks = []
        entity_name_lower = entity_name.lower()
        
        for result in results:
            metadata = result.metadata
            chunk_entity_name = metadata.get("entity_name", "")
            content = metadata.get("content", "")
            
            # Check if entity name matches
            name_matches = (
                chunk_entity_name and
                entity_name_lower in chunk_entity_name.lower()
            )
            content_matches = entity_name_lower in content.lower()
            
            if name_matches or content_matches:
                # Boost score for name matches
                score = result.score
                if name_matches:
                    score = min(1.0, score + 0.2)
                
                chunk = RetrievedChunk(
                    id=result.id,
                    file_id=metadata.get("file_id", ""),
                    file_path=metadata.get("file_path", ""),
                    content=content,
                    start_line=metadata.get("start_line", 0),
                    end_line=metadata.get("end_line", 0),
                    score=score,
                    entity_id=metadata.get("entity_id"),
                    entity_name=chunk_entity_name
                )
                chunks.append(chunk)
        
        return chunks
    
    async def retrieve_by_structure(
        self,
        repo_id: str,
        file_id: str,
        relationship: str
    ) -> list[RetrievedChunk]:
        """
        Retrieves code based on graph relationships.
        
        Args:
            repo_id: Repository to search in
            file_id: File to find relationships for
            relationship: 'imports' | 'imported_by' | 'calls' | 'called_by'
        
        Returns:
            List of RetrievedChunk objects from related files
        """
        from storage.graph_store import get_graph
        
        graph = await get_graph(repo_id)
        if not graph:
            return []
        
        related_file_ids = []
        
        for edge in graph.edges:
            if relationship == "imports" and edge.source_id == file_id:
                related_file_ids.append(edge.target_id)
            elif relationship == "imported_by" and edge.target_id == file_id:
                related_file_ids.append(edge.source_id)
        
        if not related_file_ids:
            return []
        
        # Get chunks from related files
        all_chunks = []
        for related_id in related_file_ids[:10]:  # Limit
            # Query for chunks from this file
            results = await self._vector_store.query(
                vector=[0.0] * 1536,  # Dummy vector
                top_k=5,
                filter={"repo_id": repo_id, "file_id": related_id}
            )
            
            for result in results:
                metadata = result.metadata
                chunk = RetrievedChunk(
                    id=result.id,
                    file_id=metadata.get("file_id", ""),
                    file_path=metadata.get("file_path", ""),
                    content=metadata.get("content", ""),
                    start_line=metadata.get("start_line", 0),
                    end_line=metadata.get("end_line", 0),
                    score=0.5,  # Default score for structural results
                    entity_id=metadata.get("entity_id"),
                    entity_name=metadata.get("entity_name")
                )
                all_chunks.append(chunk)
        
        return all_chunks
    
    def rerank(
        self,
        chunks: list[RetrievedChunk],
        query: str
    ) -> list[RetrievedChunk]:
        """
        Re-ranks chunks using keyword matching and heuristics.
        Improves relevance over pure embedding similarity.
        
        For better results, could use a cross-encoder model.
        
        Args:
            chunks: List of chunks to rerank
            query: The original query
        
        Returns:
            Reranked list of chunks
        """
        if not chunks:
            return chunks
        
        query_terms = set(query.lower().split())
        
        scored_chunks = []
        for chunk in chunks:
            score = chunk.score
            content_lower = chunk.content.lower()
            
            # Boost for query term matches
            matching_terms = sum(1 for term in query_terms if term in content_lower)
            term_boost = min(0.2, matching_terms * 0.05)
            score += term_boost
            
            # Boost for entity name matches
            if chunk.entity_name:
                entity_lower = chunk.entity_name.lower()
                if any(term in entity_lower for term in query_terms):
                    score += 0.15
            
            # Slight penalty for very long chunks (might be less focused)
            if len(chunk.content) > 2000:
                score -= 0.05
            
            # Boost for function/class definitions
            if any(kw in content_lower[:50] for kw in ['def ', 'class ', 'function ']):
                score += 0.05
            
            scored_chunks.append((chunk, min(1.0, score)))
        
        # Sort by score descending
        scored_chunks.sort(key=lambda x: x[1], reverse=True)
        
        # Update scores and return
        result = []
        for chunk, new_score in scored_chunks:
            chunk.score = new_score
            result.append(chunk)
        
        return result
    
    def deduplicate(
        self,
        chunks: list[RetrievedChunk]
    ) -> list[RetrievedChunk]:
        """
        Removes overlapping chunks, keeping highest scored.
        
        Two chunks overlap if they're from the same file and
        their line ranges intersect.
        
        Args:
            chunks: List of chunks to deduplicate
        
        Returns:
            Deduplicated list
        """
        if not chunks:
            return chunks
        
        # Sort by score (highest first) so we keep best versions
        sorted_chunks = sorted(chunks, key=lambda c: c.score, reverse=True)
        
        result = []
        seen_ids = set()
        
        for chunk in sorted_chunks:
            # Skip exact duplicates
            if chunk.id in seen_ids:
                continue
            
            # Check for overlapping chunks
            is_overlapping = False
            for existing in result:
                if self._chunks_overlap(chunk, existing):
                    is_overlapping = True
                    break
            
            if not is_overlapping:
                result.append(chunk)
                seen_ids.add(chunk.id)
        
        return result
    
    def _chunks_overlap(
        self,
        chunk1: RetrievedChunk,
        chunk2: RetrievedChunk
    ) -> bool:
        """Check if two chunks significantly overlap."""
        # Must be same file
        if chunk1.file_path != chunk2.file_path:
            return False
        
        # Check line overlap
        start1, end1 = chunk1.start_line, chunk1.end_line
        start2, end2 = chunk2.start_line, chunk2.end_line
        
        # Calculate overlap
        overlap_start = max(start1, start2)
        overlap_end = min(end1, end2)
        
        if overlap_start >= overlap_end:
            return False
        
        overlap_lines = overlap_end - overlap_start
        chunk1_lines = end1 - start1
        chunk2_lines = end2 - start2
        
        # Significant overlap if > 50% of either chunk
        min_lines = min(chunk1_lines, chunk2_lines)
        if min_lines > 0 and overlap_lines / min_lines > 0.5:
            return True
        
        return False
    
    async def expand_context(
        self,
        chunk: RetrievedChunk,
        repo_id: str,
        lines: int = 5
    ) -> RetrievedChunk:
        """
        Expands chunk to include surrounding lines for context.
        
        Args:
            chunk: The chunk to expand
            repo_id: Repository ID
            lines: Number of lines to add before and after
        
        Returns:
            Expanded chunk
        """
        # Get file content
        file_content = await file_store.get_file_content(chunk.file_id)
        if not file_content:
            return chunk
        
        content_lines = file_content.split('\n')
        
        # Calculate new range
        new_start = max(1, chunk.start_line - lines)
        new_end = min(len(content_lines), chunk.end_line + lines)
        
        # Extract expanded content
        new_content = '\n'.join(content_lines[new_start - 1:new_end])
        
        return RetrievedChunk(
            id=chunk.id,
            file_id=chunk.file_id,
            file_path=chunk.file_path,
            content=new_content,
            start_line=new_start,
            end_line=new_end,
            score=chunk.score,
            entity_id=chunk.entity_id,
            entity_name=chunk.entity_name
        )
    
    async def _expand_all_contexts(
        self,
        chunks: list[RetrievedChunk],
        repo_id: str,
        lines: int
    ) -> list[RetrievedChunk]:
        """Expands context for all chunks."""
        expanded = []
        for chunk in chunks:
            expanded_chunk = await self.expand_context(chunk, repo_id, lines)
            expanded.append(expanded_chunk)
        return expanded
    
    def _extract_entity_names(self, query: str) -> list[str]:
        """
        Extracts potential entity names from a query.
        
        Looks for:
        - CamelCase words
        - snake_case words
        - Words in quotes
        - Code-like identifiers
        """
        names = []
        
        # Find quoted strings
        quoted = re.findall(r'["\']([^"\']+)["\']', query)
        names.extend(quoted)
        
        # Find CamelCase words
        camel_case = re.findall(r'[A-Z][a-z]+(?:[A-Z][a-z]+)+', query)
        names.extend(camel_case)
        
        # Find snake_case words
        snake_case = re.findall(r'[a-z]+(?:_[a-z]+)+', query)
        names.extend(snake_case)
        
        # Find words that look like identifiers (after common question words)
        identifier_patterns = [
            r'where is (\w+)',
            r'what does (\w+) do',
            r'find (\w+)',
            r'locate (\w+)',
            r'how does (\w+) work',
        ]
        for pattern in identifier_patterns:
            matches = re.findall(pattern, query.lower())
            names.extend(matches)
        
        # Deduplicate while preserving order
        seen = set()
        unique_names = []
        for name in names:
            if name not in seen and len(name) > 2:
                seen.add(name)
                unique_names.append(name)
        
        return unique_names


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

retrieval_service = RetrievalService()


"""
OWNER: Shan Truong
"""