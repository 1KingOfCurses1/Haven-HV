"""
Integration Tests for Retrieval Service
========================================

These tests use REAL embeddings and vector store operations.
Will consume API tokens for embedding generation.

Run with: pytest tests/integration/ -m integration -v
Skip with: pytest tests/ -m "not integration"

Prerequisites:
- Set GEMINI_API_KEY environment variable (or LLM_API_KEY)
- ChromaDB available
"""

import pytest
import os
import sys
import uuid

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.retrieval_service import RetrievalService, RetrievalOptions
from ai.embedding_service import EmbeddingService, embedding_service
from storage.vector_store import VectorStore, vector_store
from models.question import RetrievedChunk


# Skip all tests if no API key is set
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY")),
        reason="GEMINI_API_KEY not set"
    )
]


class TestEmbeddingServiceReal:
    """Integration tests for embedding service with real API."""
    
    @pytest.fixture
    def service(self):
        return EmbeddingService()
    
    @pytest.mark.asyncio
    async def test_embed_text_returns_vector(self, service):
        """Test that embedding returns proper vector."""
        text = "def hello_world(): print('Hello, World!')"
        
        embedding = await service.embed_text(text)
        
        assert isinstance(embedding, list)
        assert len(embedding) > 0  # Should have dimensions
        assert all(isinstance(x, float) for x in embedding)
    
    @pytest.mark.asyncio
    async def test_similar_texts_have_similar_embeddings(self, service):
        """Test that similar texts produce similar embedding vectors."""
        import math
        
        text1 = "def calculate_sum(numbers): return sum(numbers)"
        text2 = "def compute_total(items): return sum(items)"
        text3 = "The weather is nice today"
        
        emb1 = await service.embed_text(text1)
        emb2 = await service.embed_text(text2)
        emb3 = await service.embed_text(text3)
        
        def cosine_similarity(a, b):
            dot = sum(x * y for x, y in zip(a, b))
            norm_a = math.sqrt(sum(x * x for x in a))
            norm_b = math.sqrt(sum(x * x for x in b))
            return dot / (norm_a * norm_b) if norm_a and norm_b else 0
        
        sim_12 = cosine_similarity(emb1, emb2)  # Similar code
        sim_13 = cosine_similarity(emb1, emb3)  # Unrelated
        
        # Similar code should be more similar than unrelated text
        assert sim_12 > sim_13
    
    @pytest.mark.asyncio
    async def test_embed_batch(self, service):
        """Test batch embedding."""
        texts = [
            "def foo(): pass",
            "def bar(): return 1",
            "class MyClass: pass"
        ]
        
        embeddings = await service.embed_batch(texts)
        
        assert len(embeddings) == len(texts)
        assert all(len(emb) > 0 for emb in embeddings)


class TestRetrievalServiceReal:
    """Integration tests for full retrieval pipeline."""
    
    @pytest.fixture
    def retrieval_service(self):
        return RetrievalService()
    
    @pytest.fixture
    def test_repo_id(self):
        """Create a unique test repo ID."""
        return f"test-repo-{uuid.uuid4().hex[:8]}"
    
    @pytest.fixture
    async def indexed_repo(self, test_repo_id):
        """Set up a test repository with indexed content."""
        # Create sample code chunks
        chunks = [
            {
                "id": f"chunk-1-{test_repo_id}",
                "content": "def authenticate_user(username, password): return check_credentials(username, password)",
                "metadata": {
                    "repo_id": test_repo_id,
                    "file_id": "file-1",
                    "file_path": "auth/login.py",
                    "start_line": 1,
                    "end_line": 3,
                    "entity_name": "authenticate_user",
                    "entity_type": "function"
                }
            },
            {
                "id": f"chunk-2-{test_repo_id}",
                "content": "class UserDatabase: def get_user(self, id): return self.db.find(id)",
                "metadata": {
                    "repo_id": test_repo_id,
                    "file_id": "file-2",
                    "file_path": "database/users.py",
                    "start_line": 1,
                    "end_line": 5,
                    "entity_name": "UserDatabase",
                    "entity_type": "class"
                }
            },
            {
                "id": f"chunk-3-{test_repo_id}",
                "content": "def calculate_total(items): return sum(item.price for item in items)",
                "metadata": {
                    "repo_id": test_repo_id,
                    "file_id": "file-3",
                    "file_path": "cart/pricing.py",
                    "start_line": 10,
                    "end_line": 12,
                    "entity_name": "calculate_total",
                    "entity_type": "function"
                }
            }
        ]
        
        # Generate embeddings and index
        em_service = EmbeddingService()
        vs = VectorStore()
        
        for chunk in chunks:
            embedding = await em_service.embed_text(chunk["content"])
            await vs.upsert(
                id=chunk["id"],
                vector=embedding,
                metadata={**chunk["metadata"], "content": chunk["content"]}
            )
        
        yield test_repo_id
        
        # Cleanup
        await vs.delete_by_repo(test_repo_id)
    
    @pytest.mark.asyncio
    async def test_retrieve_by_semantic_query(self, retrieval_service, indexed_repo):
        """Test semantic search finds relevant code."""
        query = "How do I authenticate a user?"
        
        results = await retrieval_service.retrieve(
            repo_id=indexed_repo,
            query=query,
            options=RetrievalOptions(top_k=3)
        )
        
        assert len(results) > 0
        
        # Auth-related chunk should be in results
        file_paths = [r.file_path for r in results]
        assert any("auth" in path or "login" in path for path in file_paths)
    
    @pytest.mark.asyncio
    async def test_retrieve_by_name(self, retrieval_service, indexed_repo):
        """Test name-based retrieval."""
        results = await retrieval_service.retrieve_by_name(
            repo_id=indexed_repo,
            entity_name="UserDatabase"
        )
        
        # Should find the UserDatabase class
        assert len(results) > 0
        entity_names = [r.entity_name for r in results if r.entity_name]
        assert any("UserDatabase" in name for name in entity_names)
    
    @pytest.mark.asyncio
    async def test_retrieve_with_file_filter(self, retrieval_service, indexed_repo):
        """Test filtering by file path."""
        query = "function"
        
        results = await retrieval_service.retrieve(
            repo_id=indexed_repo,
            query=query,
            options=RetrievalOptions(
                top_k=10,
                file_filter=["auth/"]
            )
        )
        
        # All results should be from auth/ path
        for result in results:
            assert "auth" in result.file_path
    
    @pytest.mark.asyncio
    async def test_deduplication(self, retrieval_service, indexed_repo):
        """Test that overlapping results are deduplicated."""
        query = "authentication login user"
        
        results = await retrieval_service.retrieve(
            repo_id=indexed_repo,
            query=query,
            options=RetrievalOptions(top_k=10)
        )
        
        # Check no duplicate IDs
        ids = [r.id for r in results]
        assert len(ids) == len(set(ids))
    
    @pytest.mark.asyncio
    async def test_relevance_scoring(self, retrieval_service, indexed_repo):
        """Test that results have relevance scores."""
        query = "user authentication"
        
        results = await retrieval_service.retrieve(
            repo_id=indexed_repo,
            query=query,
            options=RetrievalOptions(top_k=5)
        )
        
        assert all(hasattr(r, 'score') for r in results)
        assert all(0 <= r.score <= 1 for r in results)
        
        # Results should be sorted by score (highest first)
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)


class TestVectorStoreReal:
    """Integration tests for vector store operations."""
    
    @pytest.fixture
    def vs(self):
        return VectorStore()
    
    @pytest.fixture
    def test_repo_id(self):
        return f"test-vector-{uuid.uuid4().hex[:8]}"
    
    @pytest.mark.asyncio
    async def test_upsert_and_query(self, vs, test_repo_id):
        """Test basic upsert and query operations."""
        # Generate a real embedding
        em = EmbeddingService()
        text = "def example_function(): pass"
        embedding = await em.embed_text(text)
        
        # Upsert
        await vs.upsert(
            id=f"test-{test_repo_id}",
            vector=embedding,
            metadata={
                "repo_id": test_repo_id,
                "content": text,
                "file_path": "test.py"
            }
        )
        
        # Query
        results = await vs.query(
            vector=embedding,
            top_k=1,
            filter={"repo_id": test_repo_id}
        )
        
        assert len(results) == 1
        assert results[0].metadata["content"] == text
        
        # Cleanup
        await vs.delete_by_repo(test_repo_id)
    
    @pytest.mark.asyncio
    async def test_delete_by_repo(self, vs, test_repo_id):
        """Test repository deletion."""
        em = EmbeddingService()
        embedding = await em.embed_text("test content")
        
        # Add items
        for i in range(3):
            await vs.upsert(
                id=f"item-{i}-{test_repo_id}",
                vector=embedding,
                metadata={"repo_id": test_repo_id}
            )
        
        # Delete
        deleted = await vs.delete_by_repo(test_repo_id)
        assert deleted >= 3
        
        # Verify gone
        results = await vs.query(
            vector=embedding,
            top_k=10,
            filter={"repo_id": test_repo_id}
        )
        assert len(results) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
