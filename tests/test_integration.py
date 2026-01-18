"""
Test Integration
================

Integration tests combining Person 1 and Person 2 components.

Tests the complete pipeline from file parsing to Q&A:
1. Parser (Person 1) - Extract entities and imports from code
2. Graph Builder (Person 2) - Construct dependency graph
3. Graph Analyzer (Person 2) - Analyze the graph
4. Mermaid Generator (Person 2) - Generate visualization
5. Embedding Service (Person 2) - Generate code embeddings
6. Vector Store (Person 2) - Store embeddings
7. Graph Store (Person 2) - Save the graph

Verifies that all components work together correctly.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
import asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def test_full_pipeline():
    """Test the complete flow from file parsing to graph analysis."""
    print("\n[Integration] Testing Full Pipeline...")
    
    # Step 1: Use Person 1's parser
    from models.file import FileNode
    from ingestion.parser import parse_file
    
    test_code = '''
import os
from utils import helpers

def main():
    """Main entry point."""
    helpers.process()

class App:
    def run(self):
        main()
'''
    
    file = FileNode(
        id="main-file",
        repo_id="integration-test",
        path="src/main.py",
        name="main.py",
        extension=".py",
        language="python",
        content=test_code
    )
    
    # Parse using Person 1's parser
    parse_result = await parse_file(file)
    print(f"  ✓ Parser: Found {len(parse_result.entities)} entities, {len(parse_result.imports)} imports")
    
    # Step 2: Create more files for graph
    files = [
        file,
        FileNode(
            id="helpers-file", repo_id="integration-test",
            path="utils/helpers.py", name="helpers.py",
            extension=".py", language="python",
            content="def process(): pass"
        ),
    ]
    
    # Step 3: Build graph using Person 2's graph builder
    from analysis.graph_builder import build
    
    graph = build("integration-test", files, parse_result.imports)
    print(f"  ✓ Graph Builder: {len(graph.nodes)} nodes, {len(graph.edges)} edges")
    
    # Step 4: Analyze graph
    from analysis.graph_analyzer import identify_hotspots, calculate_coupling
    
    hotspots = identify_hotspots(graph)
    print(f"  ✓ Graph Analyzer: Identified {len(hotspots)} hotspots")
    
    # Step 5: Generate visualization
    from analysis.mermaid_generator import generate
    
    mermaid = generate(graph)
    assert "graph" in mermaid
    print(f"  ✓ Mermaid Generator: Generated diagram ({len(mermaid)} chars)")
    
    # Step 6: Generate embeddings
    from ai.embedding_service import embedding_service
    
    embedded = await embedding_service.embed_file(file, "integration-test")
    print(f"  ✓ Embedding Service: Created {len(embedded)} embeddings")
    
    # Step 7: Store in vector DB
    from storage.vector_store import vector_store, VectorItem
    
    items = [
        VectorItem(
            id=chunk.id,
            vector=chunk.embedding,
            metadata={"repo_id": chunk.repo_id, "file_path": chunk.metadata.get("file_path")}
        )
        for chunk in embedded
    ]
    await vector_store.upsert(items)
    print(f"  ✓ Vector Store: Stored {len(items)} vectors")
    
    # Step 8: Store graph
    from storage.graph_store import save_graph, get_graph, delete_graph
    
    await save_graph(graph)
    loaded = await get_graph("integration-test")
    assert loaded is not None
    print("  ✓ Graph Store: Saved and loaded successfully")
    
    # Cleanup
    await delete_graph("integration-test")
    print("  ✓ Integration pipeline complete!")


def run_all():
    """Run all integration tests."""
    print("\n[Integration] Running tests...")
    asyncio.run(test_full_pipeline())
    print("[Integration] All tests passed! ✓")


async def run_all_from_runner():
    """Run all tests when called from another async context."""
    print("\n[Integration] Running tests...")
    await test_full_pipeline()
    print("[Integration] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
