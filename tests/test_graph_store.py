"""
Test Graph Store
================

Unit tests for graph persistence in storage/graph_store.py.

Tests the following functionality:
- save_graph(): Save a DependencyGraph to JSON
- get_graph(): Load a DependencyGraph from JSON
- delete_graph(): Remove a graph from storage
- update_graph(): Partial update of graph data
- list_graphs(): List all stored repository IDs

Verifies correct JSON serialization/deserialization.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
import asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def test_save_and_load():
    """Test saving and loading a graph."""
    from storage.graph_store import save_graph, get_graph, delete_graph
    from models.graph import DependencyGraph, GraphNode, GraphEdge, Module, ModuleType
    
    graph = DependencyGraph(
        repo_id="test-save",
        nodes=[
            GraphNode(file_id="f1", label="main.py"),
            GraphNode(file_id="f2", label="utils.py"),
        ],
        edges=[GraphEdge(source_id="f1", target_id="f2")],
        entry_points=["f1"],
        modules=[Module(name="root", file_ids=["f1"], type=ModuleType.FEATURE)]
    )
    
    await save_graph(graph)
    print("  ✓ Graph saved")
    
    loaded = await get_graph("test-save")
    assert loaded is not None
    assert loaded.repo_id == "test-save"
    assert len(loaded.nodes) == 2
    assert len(loaded.edges) == 1
    print("  ✓ Graph loaded with correct data")
    
    # Cleanup
    await delete_graph("test-save")
    print("  ✓ Graph deleted")


async def test_list_graphs():
    """Test listing stored graphs."""
    from storage.graph_store import save_graph, list_graphs, delete_graph
    from models.graph import DependencyGraph
    
    graph = DependencyGraph(repo_id="test-list", nodes=[], edges=[], entry_points=[], modules=[])
    await save_graph(graph)
    
    graphs = await list_graphs()
    assert "test-list" in graphs
    print(f"  ✓ List graphs: {graphs}")
    
    await delete_graph("test-list")


async def test_update_graph():
    """Test partial graph update."""
    from storage.graph_store import save_graph, update_graph, get_graph, delete_graph
    from models.graph import DependencyGraph, GraphNode
    
    graph = DependencyGraph(
        repo_id="test-update",
        nodes=[GraphNode(file_id="f1", label="old.py")],
        edges=[], entry_points=[], modules=[]
    )
    await save_graph(graph)
    
    updated = await update_graph("test-update", {
        "nodes": [GraphNode(file_id="f2", label="new.py")]
    })
    
    assert updated is not None
    assert updated.nodes[0].label == "new.py"
    print("  ✓ Graph updated")
    
    await delete_graph("test-update")


async def run_all_async():
    """Run all async tests."""
    await test_save_and_load()
    await test_list_graphs()
    await test_update_graph()


def run_all():
    """Run all graph store tests."""
    print("\n[Graph Store] Running tests...")
    asyncio.run(run_all_async())
    print("[Graph Store] All tests passed! ✓")


async def run_all_from_runner():
    """Run all tests when called from another async context."""
    print("\n[Graph Store] Running tests...")
    await test_save_and_load()
    await test_list_graphs()
    await test_update_graph()
    print("[Graph Store] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
