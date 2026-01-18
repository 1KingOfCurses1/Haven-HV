"""
Main Orchestrator
=================

The central coordinator that ties all modules together. Manages the full pipeline
from repo URL to analyzed, queryable codebase.

This module serves as the integration layer between all components:
- Ingestion (Person 1): File scanning, parsing, git operations
- Analysis (Person 2): Graph building, Q&A
- Reasoning (Person 3): Refactor planning, risk calculation

FUNCTIONALITY:
- Coordinates the ingestion → parsing → analysis pipeline
- Manages async job queue for repo processing
- Provides high-level API for the FastAPI routes
- Handles errors and retries across modules

Key Methods:
    process_repository(repo_url): Clone, parse, analyze, embed
    get_repository_status(repo_id): Check processing status
    answer_question(repo_id, question): Q&A with citations
    generate_refactor_plan(repo_id, request): Create refactor plan

Usage:
    from core.orchestrator import orchestrator
    
    # Process a new repository
    repo = await orchestrator.process_repository("https://github.com/user/repo")
    
    # Ask a question
    answer = await orchestrator.answer_question(repo.id, "Where is auth handled?")
    
    # Generate refactor plan
    plan = await orchestrator.generate_refactor_plan(repo.id, "Extract auth module")

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

import asyncio
import tempfile
import os
from typing import Optional
from datetime import datetime

from models.repository import Repository, RepositoryCreate, RepositoryUpdate, RepoStatus
from models.file import FileNode, CodeEntity
from models.question import Question, Answer
from models.refactor import RefactorPlan
from models.graph import DependencyGraph


class Orchestrator:
    """
    Central orchestrator that coordinates all system components.
    
    This class is the main entry point for all high-level operations,
    delegating to specialized services for specific tasks.
    """
    
    def __init__(self):
        """Initialize the orchestrator with lazy-loaded dependencies."""
        self._initialized = False
    
    async def _ensure_initialized(self):
        """Lazy initialization of database and services."""
        if self._initialized:
            return
        
        try:
            from storage.db import init_db
            await init_db()
            self._initialized = True
        except Exception as e:
            print(f"Orchestrator initialization error: {e}")
            # Continue anyway - some operations may still work
            self._initialized = True
    
    # =========================================================================
    # Repository Processing Pipeline
    # =========================================================================
    
    async def process_repository(
        self,
        repo_id: str,
        branch: Optional[str] = None
    ) -> Repository:
        """
        Main entry point for processing a repository.
        
        IMPORTANT: The repo record MUST already exist in DB (created by API route).
        This method loads it by ID and processes it through the analysis pipeline.
        
        Pipeline:
        1. Get existing repository record by ID
        2. Clone repository (status: cloning)
        3. Scan and parse files (status: parsing)
        4. Build dependency graph (status: analyzing)
        5. Generate embeddings (status: analyzing)
        6. Mark ready (status: ready)
        
        Args:
            repo_id: Repository ID (created by API route before calling this)
            branch: Optional branch name (defaults to main)
        
        Returns:
            Repository object with final status
        
        Raises:
            Exception: If any step fails (status set to error)
        """
        print(f"DEBUG: Orchestrator.process_repository called for repo_id={repo_id}")
        await self._ensure_initialized()
        
        from storage.repo_store import get_by_id, update_status, update
        from ingestion.git_service import clone, validate_url, extract_repo_info, cleanup, get_base_repo_url
        
        from ingestion.file_scanner import scan as scan_files, get_language_stats
        from ingestion.parser import parse_file
        from storage.file_store import FileStore
        from storage.graph_store import save_graph
        from ai.embedding_service import embedding_service
        from storage.vector_store import vector_store, VectorItem
        
        # Step 1: Get existing repository record by ID (created by API route)
        repo = await get_by_id(repo_id)
        if not repo:
            raise ValueError(f"Repository not found for ID: {repo_id}")
        
        # Get URL from the repo record
        repo_url = repo.url
        print(f"DB: Found repository: id={repo.id}, url={repo_url}, user_id={getattr(repo, 'user_id', 'N/A')}")
        
        local_path = None
        try:
            # Step 2: Clone repository
            print(f"[STEP 2/6] Cloning repository...")
            await update_status(repo.id, RepoStatus.CLONING)
            print(f"GIT: Cloning {repo_url}...")

            try:
                owner, name = extract_repo_info(repo_url)
                local_path = tempfile.mkdtemp(prefix=f"repo_{name}_")

                await clone(repo_url, local_path, branch)
                print(f"✓ OK: Cloned to {local_path}")
            except Exception as clone_error:
                print(f"✗ CLONE FAILED: {clone_error}")
                raise
            
            # Step 3: Scan and parse files
            print(f"[STEP 3/6] Scanning and parsing files...")
            await update_status(repo.id, RepoStatus.PARSING)
            print("SCAN: Scanning files...")

            try:
                files = await scan_files(local_path, repo.id)
                print(f"   Found {len(files)} files")

                # Parse each file for entities
                all_entities = []
                all_imports = []
                for file in files:
                    try:
                        result = await parse_file(file)
                        all_entities.extend(result.entities)
                        all_imports.extend(result.imports)
                    except Exception as parse_error:
                        print(f"   ⚠ Warning: Failed to parse {file.path}: {parse_error}")
                        # Continue with other files

                print(f"   Extracted {len(all_entities)} entities, {len(all_imports)} imports")

                # Save files and entities to database
                from storage.file_store import create_files, create_entities
                print(f"   Saving {len(files)} files to database...")
                await create_files(files)
                print(f"   Saving {len(all_entities)} entities to database...")
                await create_entities(all_entities)
                print(f"✓ OK: Files and entities saved")

            except Exception as scan_error:
                print(f"✗ SCAN/PARSE FAILED: {scan_error}")
                raise
            
            # Step 4: Build dependency graph
            print(f"[STEP 4/6] Building dependency graph...")
            await update_status(repo.id, RepoStatus.ANALYZING)
            print("GRAPH: Building dependency graph...")

            try:
                from analysis.graph_builder import build as build_graph
                graph = build_graph(repo.id, files, all_imports)
                await save_graph(graph)
                print(f"✓ OK: Graph built - {len(graph.nodes)} nodes, {len(graph.edges)} edges")
            except Exception as graph_error:
                print(f"✗ GRAPH BUILD FAILED: {graph_error}")
                # Non-critical - continue without graph
                print("   ⚠ Continuing without dependency graph")
            
            # Step 5: Generate embeddings
            print(f"[STEP 5/6] Generating embeddings...")
            print("EMBED: Generating embeddings...")

            try:
                chunks = await embedding_service.embed_repository(repo.id, files, all_entities)

                # Store in vector database
                print(f"   Creating vector items for {len(chunks)} chunks...")
                vector_items = [
                    VectorItem(
                        id=chunk.id,
                        vector=chunk.embedding,
                        metadata={
                            "repo_id": repo.id,
                            "file_id": chunk.file_id,
                            "file_path": chunk.metadata.get("file_path", ""),
                            "content": chunk.content[:1000],  # Truncate for metadata
                            "start_line": chunk.start_line,
                            "end_line": chunk.end_line,
                            "entity_id": chunk.entity_id,
                            "entity_name": chunk.metadata.get("entity_name"),
                            "type": chunk.metadata.get("type", "chunk")
                        }
                    )
                    for chunk in chunks
                ]

                print(f"   Upserting {len(vector_items)} vectors to database...")
                await vector_store.upsert(vector_items)
                print(f"✓ OK: Stored {len(vector_items)} embeddings")

            except Exception as embed_error:
                print(f"✗ EMBEDDING FAILED: {embed_error}")
                import traceback
                traceback.print_exc()
                # Critical error - embeddings are required for Q&A
                raise
            
            # Step 6: Mark as ready
            print(f"[STEP 6/6] Finalizing repository...")

            try:
                lang_stats = await get_language_stats(files)
                languages = list(lang_stats.keys())
                total_lines = sum(f.line_count for f in files)

                print(f"   Updating repository status to READY...")
                await update(repo.id, RepositoryUpdate(
                    status=RepoStatus.READY,
                    local_path=local_path,
                    file_count=len(files),
                    line_count=total_lines,
                    languages=languages,
                    analyzed_at=datetime.utcnow()
                ))

                print(f"✅ Repository ready! ID: {repo.id}")
                print(f"   Files: {len(files)}")
                print(f"   Lines: {total_lines}")
                print(f"   Languages: {', '.join(languages)}")

                # Get updated repo
                from storage.repo_store import get_by_id
                final_repo = await get_by_id(repo.id)
                print(f"   Final status: {final_repo.status}")
                return final_repo

            except Exception as finalize_error:
                print(f"✗ FINALIZATION FAILED: {finalize_error}")
                import traceback
                traceback.print_exc()
                raise
            
        except Exception as e:
            print(f"❌ Error processing repository: {e}")
            await update_status(repo.id, RepoStatus.ERROR, str(e))
            
            # Cleanup on error
            if local_path and os.path.exists(local_path):
                cleanup(local_path)
            
            raise
    
    async def get_repository(self, repo_id: str) -> Optional[Repository]:
        """
        Get repository by ID.
        
        Args:
            repo_id: Repository identifier
        
        Returns:
            Repository object or None if not found
        """
        await self._ensure_initialized()
        
        from storage.repo_store import get_by_id
        return await get_by_id(repo_id)
    
    async def get_repository_status(self, repo_id: str) -> Optional[dict]:
        """
        Get current processing status of a repository.
        
        Returns:
            Dict with status, progress, and message
        """
        await self._ensure_initialized()
        
        repo = await self.get_repository(repo_id)
        if not repo:
            return None
        
        # Calculate approximate progress based on status
        progress_map = {
            RepoStatus.PENDING: 0,
            RepoStatus.CLONING: 20,
            RepoStatus.PARSING: 50,
            RepoStatus.ANALYZING: 80,
            RepoStatus.READY: 100,
            RepoStatus.ERROR: 0
        }
        
        message_map = {
            RepoStatus.PENDING: "Waiting to start...",
            RepoStatus.CLONING: "Cloning repository...",
            RepoStatus.PARSING: "Parsing files and extracting entities...",
            RepoStatus.ANALYZING: "Building graph and generating embeddings...",
            RepoStatus.READY: "Analysis complete!",
            RepoStatus.ERROR: f"Error: {repo.error_message}"
        }
        
        return {
            "status": repo.status,
            "progress": progress_map.get(repo.status, 0),
            "message": message_map.get(repo.status, "Unknown status")
        }
    
    async def list_repositories(
        self,
        limit: int = 100,
        offset: int = 0,
        user_id: Optional[str] = None
    ) -> list[Repository]:
        """
        List repositories with optional user filtering.
        
        Args:
            limit: Max repos to return
            offset: Pagination offset
            user_id: If provided, only return repos owned by this user
        
        Returns:
            List of Repository objects (empty if no user_id and no guest repos)
        """
        await self._ensure_initialized()
        
        from storage.repo_store import list_all
        return await list_all(limit, offset, user_id=user_id)
    
    async def delete_repository(self, repo_id: str) -> bool:
        """
        Delete repository and all associated data.
        
        Cleans up:
        - Database records (files, entities, questions)
        - Graph storage
        - Vector embeddings
        - Local cloned files
        
        Returns:
            True if deleted, False if not found
        """
        await self._ensure_initialized()
        
        from storage.repo_store import get_by_id, delete
        from storage.graph_store import delete_graph
        from storage.vector_store import vector_store
        from ingestion.git_service import cleanup
        
        repo = await get_by_id(repo_id)
        if not repo:
            return False
        
        # Delete vector embeddings
        await vector_store.delete_by_repo(repo_id)
        
        # Delete graph
        await delete_graph(repo_id)
        
        # Cleanup local files
        if repo.local_path and os.path.exists(repo.local_path):
            cleanup(repo.local_path)
        
        # Delete from database (cascades to files, entities, questions)
        await delete(repo_id)
        
        return True
    
    # =========================================================================
    # Question Answering
    # =========================================================================
    
    async def answer_question(
        self,
        repo_id: str,
        question: str,
        summary: str = "",
        user_profile: Optional[dict] = None,
        response_depth: str = "standard"
    ) -> Answer:
        """
        Answer a question about the repository.
        
        Uses RAG (Retrieval Augmented Generation):
        1. Embed the question
        2. Search for relevant code chunks
        3. Send context + question to LLM
        4. Parse citations from response
        
        Args:
            repo_id: Repository to query
            question: Natural language question
            summary: Conversation summary for context
            user_profile: Global user profile (name, school, etc.) for personalization
            response_depth: "brief", "standard", or "in_depth" for adaptive verbosity
        
        Returns:
            Answer object with text and citations
        """
        await self._ensure_initialized()
        
        # Verify repository exists and is ready
        repo = await self.get_repository(repo_id)
        if not repo:
            raise ValueError(f"Repository not found: {repo_id}")
        if repo.status != RepoStatus.READY:
            raise ValueError(f"Repository not ready: {repo.status}")
        
        from reasoning.question_answerer import question_answerer
        from storage.question_store import question_store
        
        # Get repository metadata for context
        repo_meta = {
            "name": repo.name,
            "url": repo.url,
            "owner": repo.url.split("github.com/")[1].split("/")[0] if "github.com/" in repo.url else "Unknown",
            "description": repo.error_message if repo.status == RepoStatus.ERROR else "", # Using fields available
            "file_count": repo.file_count,
            "line_count": repo.line_count
        }

        # Get recent history
        history = await self.get_question_history(repo_id, limit=5)

        # Generate answer with user profile and response depth
        answer = await question_answerer.answer(
            repo_id, 
            question, 
            history, 
            summary=summary, 
            repo_metadata=repo_meta,
            user_profile=user_profile,
            response_depth=response_depth  # Pass depth level for adaptive verbosity
        )
        
        # Save to history
        q = Question(repo_id=repo_id, text=question)
        await question_store.save_question(q, answer)
        
        return answer
    
    async def get_question_history(
        self,
        repo_id: str,
        limit: int = 50,
        offset: int = 0
    ) -> list[Question]:
        """Get question history for a repository."""
        await self._ensure_initialized()
        
        from storage.question_store import question_store
        return await question_store.get_questions_for_repo(repo_id, limit, offset)
    
    # =========================================================================
    # Refactor Planning
    # =========================================================================
    
    async def generate_refactor_plan(
        self,
        repo_id: str,
        request: str
    ) -> RefactorPlan:
        """
        Generate a refactor plan with risk assessment.
        
        Process:
        1. Analyze the refactor request
        2. Identify affected files from graph
        3. Calculate risk scores
        4. Generate multiple options
        5. Create PR breakdown
        
        Args:
            repo_id: Repository to refactor
            request: Natural language refactor request
        
        Returns:
            RefactorPlan with options and risk scores
        """
        await self._ensure_initialized()
        
        # Verify repository exists and is ready
        repo = await self.get_repository(repo_id)
        if not repo:
            raise ValueError(f"Repository not found: {repo_id}")
        if repo.status != RepoStatus.READY:
            raise ValueError(f"Repository not ready: {repo.status}")
        
        from reasoning.refactor_planner import refactor_planner
        
        # Generate refactor plan (graph is fetched internally)
        plan = await refactor_planner.plan(repo_id, request)
        
        return plan
    
    # =========================================================================
    # Graph & Diagram Access
    # =========================================================================
    
    async def get_dependency_graph(self, repo_id: str) -> Optional[DependencyGraph]:
        """Get the dependency graph for a repository."""
        await self._ensure_initialized()
        
        from storage.graph_store import get_graph
        return await get_graph(repo_id)
    
    async def get_mermaid_diagram(
        self,
        repo_id: str,
        direction: str = "TD",
        max_nodes: int = 50,
        group_by_module: bool = True
    ) -> Optional[str]:
        """
        Generate Mermaid diagram for visualization.
        
        Args:
            repo_id: Repository ID
            direction: Diagram direction (TD, LR, BT, RL)
            max_nodes: Max nodes before clustering
            group_by_module: Whether to group by module
        
        Returns:
            Mermaid diagram string or None
        """
        await self._ensure_initialized()
        
        from storage.graph_store import get_graph
        from analysis.mermaid_generator import generate, DiagramOptions
        
        graph = await get_graph(repo_id)
        if not graph:
            return None
        
        options = DiagramOptions(
            direction=direction,
            max_nodes=max_nodes,
            group_by_module=group_by_module
        )
        
        return generate(graph, options)
    
    async def get_file_structure(self, repo_id: str) -> Optional[dict]:
        """Get file tree structure for a repository."""
        await self._ensure_initialized()
        
        from storage.file_store import FileStore
        
        file_store = FileStore()
        files = await file_store.get_files_for_repo(repo_id)
        
        if not files:
            return None
        
        return {
            "files": [
                {
                    "id": f.id,
                    "path": f.path,
                    "language": f.language,
                    "line_count": f.line_count
                }
                for f in files
            ],
            "total_files": len(files),
            "total_lines": sum(f.line_count for f in files)
        }


# Singleton instance
orchestrator = Orchestrator()