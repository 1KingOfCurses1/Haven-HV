"""
Test Embedding Service
======================

Unit tests for code embedding generation in ai/embedding_service.py.

Tests the following functionality:
- embed_text(): Single text embedding
- embed_batch(): Batch embedding for efficiency
- chunk_file(): Splitting large files into chunks
- embed_file(): Embedding all chunks of a file
- embed_entity(): Embedding a single code entity

Uses mock embeddings when OpenAI API is unavailable.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
import asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def test_embed_text():
    """Test single text embedding."""
    from ai.embedding_service import embedding_service
    
    embedding = await embedding_service.embed_text("def hello_world(): pass")
    assert len(embedding) == 768  # Gemini embedding dimensions
    assert all(isinstance(x, float) for x in embedding)
    print(f"  ✓ Text embedding: {len(embedding)} dimensions")


async def test_embed_batch():
    """Test batch embedding."""
    from ai.embedding_service import embedding_service
    
    texts = ["function one", "function two", "function three"]
    embeddings = await embedding_service.embed_batch(texts)
    assert len(embeddings) == 3
    assert all(len(e) == 768 for e in embeddings)  # Gemini
    print(f"  ✓ Batch embedding: {len(embeddings)} vectors")


def test_chunking():
    """Test file chunking logic."""
    from ai.embedding_service import embedding_service
    from models.file import FileNode
    
    # Small file - should be single chunk
    small_file = FileNode(
        id="small", repo_id="test", path="small.py",
        name="small.py", extension=".py", language="python",
        content="def foo(): pass"
    )
    chunks = embedding_service.chunk_file(small_file)
    assert len(chunks) == 1
    print("  ✓ Small file: single chunk")
    
    # Large file - should be multiple chunks
    large_file = FileNode(
        id="large", repo_id="test", path="large.py",
        name="large.py", extension=".py", language="python",
        content="\n".join([f"def function_{i}(): pass" for i in range(200)])
    )
    chunks = embedding_service.chunk_file(large_file, max_tokens=100)
    assert len(chunks) > 1
    print(f"  ✓ Large file: {len(chunks)} chunks")


async def test_embed_file():
    """Test file embedding."""
    from ai.embedding_service import embedding_service
    from models.file import FileNode
    
    file = FileNode(
        id="test", repo_id="repo1", path="test.py",
        name="test.py", extension=".py", language="python",
        content="def hello():\n    return 'world'"
    )
    
    chunks = await embedding_service.embed_file(file, "repo1")
    assert len(chunks) >= 1
    assert chunks[0].repo_id == "repo1"
    assert len(chunks[0].embedding) == 768  # Gemini
    print(f"  ✓ File embedding: {len(chunks)} chunks embedded")


async def test_embed_entity():
    """Test entity embedding."""
    from ai.embedding_service import embedding_service
    from models.file import FileNode, CodeEntity, EntityType
    
    file = FileNode(
        id="test", repo_id="repo1", path="test.py",
        name="test.py", extension=".py", language="python",
        content="def hello():\n    '''Say hello'''\n    return 'world'"
    )
    
    entity = CodeEntity(
        id="e1", file_id="test", name="hello",
        type=EntityType.FUNCTION,
        start_line=1, end_line=3,
        signature="def hello()"
    )
    
    chunk = await embedding_service.embed_entity(entity, file, "repo1")
    assert chunk is not None
    assert chunk.entity_id == "e1"
    print("  ✓ Entity embedding with signature and docstring")


async def run_all_async():
    """Run all async tests."""
    await test_embed_text()
    await test_embed_batch()
    test_chunking()
    await test_embed_file()
    await test_embed_entity()


async def run_all_async():
    """Run all async tests."""
    await test_embed_text()
    await test_embed_batch()
    test_chunking()
    await test_embed_file()
    await test_embed_entity()


def run_all():
    """Run all embedding service tests."""
    print("\n[Embedding Service] Running tests...")
    asyncio.run(run_all_async())
    print("[Embedding Service] All tests passed! ✓")


async def run_all_from_runner():
    """Run all tests when called from another async context."""
    print("\n[Embedding Service] Running tests...")
    await test_embed_text()
    await test_embed_batch()
    test_chunking()
    await test_embed_file()
    await test_embed_entity()
    print("[Embedding Service] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
