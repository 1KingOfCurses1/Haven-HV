"""
Test Vector Store
=================

Unit tests for vector storage and retrieval in storage/vector_store.py.

Tests the following functionality:
- upsert(): Insert or update vectors
- query(): Similarity search with optional filtering
- count(): Get total vector count

Uses in-memory fallback when ChromaDB is not available.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
import asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def test_upsert():
    """Test vector upsert."""
    from storage.vector_store import vector_store, VectorItem
    from ai.embedding_service import embedding_service
    
    embedding = await embedding_service.embed_text("test content")
    
    items = [
        VectorItem(id="v1", vector=embedding, metadata={"repo_id": "test", "file": "a.py"}),
        VectorItem(id="v2", vector=embedding, metadata={"repo_id": "test", "file": "b.py"}),
    ]
    
    await vector_store.upsert(items)
    print("  ✓ Vector upsert")


async def test_query():
    """Test vector similarity query."""
    from storage.vector_store import vector_store
    from ai.embedding_service import embedding_service
    
    query_vec = await embedding_service.embed_text("test query")
    results = await vector_store.query(query_vec, top_k=5)
    
    assert isinstance(results, list)
    print(f"  ✓ Vector query: {len(results)} results")


async def test_query_with_filter():
    """Test vector query with metadata filter."""
    from storage.vector_store import vector_store
    from ai.embedding_service import embedding_service
    
    query_vec = await embedding_service.embed_text("test query")
    results = await vector_store.query(
        query_vec, 
        top_k=5, 
        filter={"repo_id": "test"}
    )
    
    assert all(r.metadata.get("repo_id") == "test" for r in results if r.metadata)
    print(f"  ✓ Filtered query: {len(results)} results")


async def test_count():
    """Test vector count."""
    from storage.vector_store import vector_store
    
    count = await vector_store.count()
    assert count >= 0
    print(f"  ✓ Vector count: {count}")


async def run_all_async():
    """Run all async tests."""
    await test_upsert()
    await test_query()
    await test_query_with_filter()
    await test_count()


def run_all():
    """Run all vector store tests."""
    print("\n[Vector Store] Running tests...")
    asyncio.run(run_all_async())
    print("[Vector Store] All tests passed! ✓")


async def run_all_from_runner():
    """Run all tests when called from another async context."""
    print("\n[Vector Store] Running tests...")
    await test_upsert()
    await test_query()
    await test_query_with_filter()
    await test_count()
    print("[Vector Store] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
