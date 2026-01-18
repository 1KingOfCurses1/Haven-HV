"""
Vector Store
============

Manages vector embeddings for semantic search using ChromaDB.

This module provides vector similarity search capabilities for the Q&A
system. Code chunks are stored as high-dimensional vectors, enabling
semantic search - finding code by meaning rather than exact keywords.

KEY CONCEPTS:
-------------
1. Vector Embeddings: 768-dimensional vectors (Gemini) or 1536-dimensional (OpenAI) representing code meaning
2. Cosine Similarity: Measures how similar two vectors are (0-1 scale)
3. Top-K Retrieval: Returns the K most similar results to a query

STORAGE BACKENDS:
-----------------
Primary: ChromaDB (local vector database)
    - Persists to disk for durability
    - Uses HNSW index for fast approximate search
    - Supports metadata filtering

Fallback: InMemoryCollection
    - Used when ChromaDB is unavailable
    - Full functionality but not persisted
    - Useful for testing

SIMILARITY SEARCH:
------------------
The query() method:
1. Takes a query vector (embedded question/code)
2. Computes cosine similarity against all stored vectors
3. Returns top-K most similar results with scores
4. Optionally filters by metadata (e.g., repo_id)

CLASSES:
--------
- VectorItem: Data structure for storing a vector
- VectorResult: Data structure for search results
- VectorStore: Main class for all vector operations
- InMemoryCollection: Fallback when ChromaDB unavailable

METHODS:
--------
- upsert(): Insert or update vectors (idempotent)
- upsert_batch(): Batch insert for efficiency
- query(): Semantic similarity search
- delete_by_repo(): Remove all vectors for a repository
- delete_by_filter(): Remove vectors matching criteria
- count(): Get total vector count

USAGE EXAMPLE:
--------------
    from storage.vector_store import vector_store, VectorItem
    
    # Store a vector
    item = VectorItem(id="chunk1", vector=[0.1, 0.2, ...], metadata={"repo_id": "abc"})
    await vector_store.upsert([item])
    
    # Search for similar vectors
    results = await vector_store.query(query_vector, top_k=10)

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional
from pydantic import BaseModel, Field
import uuid

from core.config import config


class VectorItem(BaseModel):
    """An item to store in the vector database."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    vector: list[float]
    metadata: dict = Field(default_factory=dict)


class VectorResult(BaseModel):
    """A result from vector similarity search."""
    id: str
    score: float
    metadata: dict = Field(default_factory=dict)


class VectorStore:
    """
    Vector store using ChromaDB for local development.
    Can be swapped for Pinecone in production.
    """
    
    def __init__(self):
        self._client = None
        self._collection = None
        self._collection_name = config.vector_store.collection_name
        self._persist_dir = config.vector_store.persist_directory
    
    async def _get_collection(self):
        """Lazy initialization of ChromaDB collection."""
        if self._collection is None:
            try:
                import chromadb
                
                # Try modern persistent client first
                try:
                    self._client = chromadb.PersistentClient(
                        path=self._persist_dir
                    )
                except Exception:
                    # Fall back to ephemeral client
                    self._client = chromadb.Client()
                
                self._collection = self._client.get_or_create_collection(
                    name=self._collection_name,
                    metadata={"hnsw:space": "cosine"}
                )
            except Exception as e:
                print(f"ChromaDB initialization error: {e}")
                # Use in-memory fallback
                self._collection = InMemoryCollection()
        
        return self._collection
    
    async def upsert(self, items: list[VectorItem]) -> None:
        """
        Inserts or updates vectors. Batches for efficiency.
        """
        if not items:
            return
        
        await self.upsert_batch(items)
    
    async def upsert_batch(
        self, 
        items: list[VectorItem], 
        batch_size: int = 100
    ) -> None:
        """
        Upserts in batches to avoid memory issues.
        """
        collection = await self._get_collection()
        
        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]
            
            ids = [item.id for item in batch]
            embeddings = [item.vector for item in batch]
            metadatas = [item.metadata for item in batch]
            
            # ChromaDB upsert
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                metadatas=metadatas
            )
    
    async def query(
        self,
        vector: list[float],
        top_k: int = 10,
        filter: Optional[dict] = None
    ) -> list[VectorResult]:
        """
        Queries similar vectors.
        Filter example: {'repo_id': 'abc123', 'type': 'entity'}
        """
        collection = await self._get_collection()
        
        # Build ChromaDB where clause
        where = None
        if filter:
            where = filter
        
        try:
            results = collection.query(
                query_embeddings=[vector],
                n_results=top_k,
                where=where
            )
            
            # Parse results
            vector_results = []
            if results and results.get("ids") and results["ids"][0]:
                ids = results["ids"][0]
                distances = results.get("distances", [[]])[0]
                metadatas = results.get("metadatas", [[]])[0]
                
                for i, id_ in enumerate(ids):
                    # Convert distance to similarity score (cosine)
                    distance = distances[i] if i < len(distances) else 0
                    score = 1.0 - distance  # Cosine similarity
                    
                    metadata = metadatas[i] if i < len(metadatas) else {}
                    
                    vector_results.append(VectorResult(
                        id=id_,
                        score=score,
                        metadata=metadata
                    ))
            
            return vector_results
        
        except Exception as e:
            print(f"Vector query error: {e}")
            return []
    
    async def delete_by_repo(self, repo_id: str) -> int:
        """
        Deletes all vectors for a repository.
        Returns count deleted.
        """
        return await self.delete_by_filter({"repo_id": repo_id})
    
    async def delete_by_filter(self, filter: dict) -> int:
        """
        Deletes vectors matching filter.
        """
        collection = await self._get_collection()
        
        try:
            # First query to get IDs
            results = collection.get(
                where=filter,
                limit=10000
            )
            
            if results and results.get("ids"):
                ids = results["ids"]
                collection.delete(ids=ids)
                return len(ids)
            
            return 0
        except Exception as e:
            print(f"Delete error: {e}")
            return 0
    
    async def count(self, repo_id: Optional[str] = None) -> int:
        """Returns the number of vectors stored."""
        collection = await self._get_collection()
        
        try:
            if repo_id:
                results = collection.get(where={"repo_id": repo_id})
                return len(results.get("ids", []))
            else:
                return collection.count()
        except Exception:
            return 0


class InMemoryCollection:
    """Simple in-memory fallback when ChromaDB isn't available."""
    
    def __init__(self):
        self._data: dict[str, dict] = {}
    
    def upsert(self, ids: list, embeddings: list, metadatas: list):
        for id_, emb, meta in zip(ids, embeddings, metadatas):
            self._data[id_] = {"embedding": emb, "metadata": meta}
    
    def query(
        self, 
        query_embeddings: list, 
        n_results: int = 10,
        where: Optional[dict] = None
    ) -> dict:
        import math
        
        query_vec = query_embeddings[0]
        
        # Calculate cosine similarity for all items
        scores = []
        for id_, item in self._data.items():
            # Apply filter
            if where:
                matches = all(
                    item["metadata"].get(k) == v 
                    for k, v in where.items()
                )
                if not matches:
                    continue
            
            # Cosine similarity
            emb = item["embedding"]
            dot = sum(a * b for a, b in zip(query_vec, emb))
            norm_q = math.sqrt(sum(a * a for a in query_vec))
            norm_e = math.sqrt(sum(b * b for b in emb))
            
            if norm_q > 0 and norm_e > 0:
                similarity = dot / (norm_q * norm_e)
                distance = 1.0 - similarity
            else:
                distance = 1.0
            
            scores.append((id_, distance, item["metadata"]))
        
        # Sort by distance (ascending)
        scores.sort(key=lambda x: x[1])
        top = scores[:n_results]
        
        return {
            "ids": [[s[0] for s in top]],
            "distances": [[s[1] for s in top]],
            "metadatas": [[s[2] for s in top]]
        }
    
    def get(self, where: Optional[dict] = None, limit: int = 10000) -> dict:
        ids = []
        for id_, item in self._data.items():
            if where:
                matches = all(
                    item["metadata"].get(k) == v 
                    for k, v in where.items()
                )
                if matches:
                    ids.append(id_)
            else:
                ids.append(id_)
        return {"ids": ids[:limit]}
    
    def delete(self, ids: list):
        for id_ in ids:
            self._data.pop(id_, None)
    
    def count(self) -> int:
        return len(self._data)

# =============================================================================
# PROVIDER FACTORY
# =============================================================================

def get_vector_store():
    """
    Get the configured vector store implementation.
    
    Supports:
    - chroma (default): Local ChromaDB for development
    - mongodb: MongoDB Atlas for cloud deployment (Best Use of MongoDB Atlas prize!)
    
    Configure via VECTOR_PROVIDER env var or config.
    """
    provider = config.vector_store.provider.lower()
    
    if provider == "mongodb":
        try:
            from storage.mongodb_vector_store import mongodb_vector_store
            print("[VectorStore] Using MongoDB Atlas")
            return mongodb_vector_store
        except ImportError as e:
            print(f"[VectorStore] MongoDB not available ({e}), falling back to ChromaDB")
            return VectorStore()
    else:
        # Default to ChromaDB
        print("[VectorStore] Using ChromaDB")
        return VectorStore()


# Singleton instance - uses configured provider
vector_store = get_vector_store()