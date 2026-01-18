"""
Test Graph Analyzer
===================

Unit tests for graph analysis algorithms in analysis/graph_analyzer.py.

Tests the following algorithms:
- find_circular_dependencies(): Cycle detection using Tarjan's SCC
- calculate_blast_radius(): Impact analysis for file changes
- get_transitive_dependencies(): Find all imports (direct + indirect)
- get_transitive_dependents(): Find all dependents (direct + indirect)
- find_shortest_path(): BFS shortest path between files
- calculate_coupling(): Robert Martin's stability metrics
- identify_hotspots(): Find problematic highly-connected files

Uses mock graphs to verify algorithm correctness.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def create_test_graph():
    """Create a simple acyclic test graph."""
    from models.graph import DependencyGraph, GraphNode, GraphEdge, NodeMetrics
    
    nodes = [
        GraphNode(id="n1", file_id="f1", label="a.py", metrics=NodeMetrics(in_degree=0, out_degree=2)),
        GraphNode(id="n2", file_id="f2", label="b.py", metrics=NodeMetrics(in_degree=1, out_degree=1)),
        GraphNode(id="n3", file_id="f3", label="c.py", metrics=NodeMetrics(in_degree=2, out_degree=0)),
        GraphNode(id="n4", file_id="f4", label="d.py", metrics=NodeMetrics(in_degree=1, out_degree=1)),
    ]
    edges = [
        GraphEdge(id="e1", source_id="f1", target_id="f2"),
        GraphEdge(id="e2", source_id="f1", target_id="f3"),
        GraphEdge(id="e3", source_id="f2", target_id="f3"),
        GraphEdge(id="e4", source_id="f2", target_id="f4"),
    ]
    return DependencyGraph(
        repo_id="test",
        nodes=nodes,
        edges=edges,
        entry_points=["f1"],
        modules=[]
    )


def create_cyclic_graph():
    """Create a graph with a circular dependency."""
    from models.graph import DependencyGraph, GraphNode, GraphEdge, NodeMetrics
    
    nodes = [
        GraphNode(id="n1", file_id="f1", label="a.py", metrics=NodeMetrics()),
        GraphNode(id="n2", file_id="f2", label="b.py", metrics=NodeMetrics()),
        GraphNode(id="n3", file_id="f3", label="c.py", metrics=NodeMetrics()),
    ]
    edges = [
        GraphEdge(id="e1", source_id="f1", target_id="f2"),
        GraphEdge(id="e2", source_id="f2", target_id="f3"),
        GraphEdge(id="e3", source_id="f3", target_id="f1"),  # Creates cycle
    ]
    return DependencyGraph(repo_id="cyclic", nodes=nodes, edges=edges, entry_points=[], modules=[])


def test_find_circular_dependencies():
    """Test cycle detection algorithm."""
    from analysis.graph_analyzer import find_circular_dependencies
    
    # Test with acyclic graph
    acyclic = create_test_graph()
    cycles = find_circular_dependencies(acyclic)
    assert len(cycles) == 0
    print("  ✓ No cycles in acyclic graph")
    
    # Test with cyclic graph
    cyclic = create_cyclic_graph()
    cycles = find_circular_dependencies(cyclic)
    assert len(cycles) >= 1
    print(f"  ✓ Detected {len(cycles)} cycle(s) in cyclic graph")


def test_blast_radius():
    """Test blast radius calculation."""
    from analysis.graph_analyzer import calculate_blast_radius
    
    graph = create_test_graph()
    
    # Blast radius of f3 (a leaf node)
    result = calculate_blast_radius(graph, ["f3"])
    assert result.transitive_dependents >= 2  # f1 and f2 depend on f3
    print(f"  ✓ Blast radius for leaf: {result.transitive_dependents} files affected")
    
    # Blast radius of root
    result = calculate_blast_radius(graph, ["f1"])
    assert result.transitive_dependents == 0  # Nothing depends on f1
    print(f"  ✓ Blast radius for root: {result.transitive_dependents} files affected")


def test_transitive_dependencies():
    """Test transitive dependency traversal."""
    from analysis.graph_analyzer import get_transitive_dependencies, get_transitive_dependents
    
    graph = create_test_graph()
    
    # f1 depends on f2, f3 (and f2 depends on f3, f4)
    deps = get_transitive_dependencies(graph, "f1")
    assert len(deps) >= 2
    print(f"  ✓ Transitive dependencies of f1: {deps}")
    
    # What depends on f3?
    dependents = get_transitive_dependents(graph, "f3")
    assert len(dependents) >= 2
    print(f"  ✓ Transitive dependents of f3: {dependents}")


def test_shortest_path():
    """Test shortest path finding."""
    from analysis.graph_analyzer import find_shortest_path
    
    graph = create_test_graph()
    
    path = find_shortest_path(graph, "f1", "f4")
    assert len(path) >= 2
    assert path[0] == "f1"
    assert path[-1] == "f4"
    print(f"  ✓ Shortest path f1→f4: {path}")
    
    # No path exists
    path = find_shortest_path(graph, "f4", "f1")
    assert len(path) == 0
    print("  ✓ No path f4→f1 (correct)")


def test_coupling_metrics():
    """Test coupling metrics calculation."""
    from analysis.graph_analyzer import calculate_coupling
    
    graph = create_test_graph()
    
    coupling = calculate_coupling(graph, "f2")
    assert coupling.afferent >= 1  # f1 imports f2
    assert coupling.efferent >= 1  # f2 imports f3, f4
    assert 0 <= coupling.instability <= 1
    print(f"  ✓ Coupling for f2: afferent={coupling.afferent}, efferent={coupling.efferent}, instability={coupling.instability:.2f}")


def test_hotspots():
    """Test hotspot detection."""
    from analysis.graph_analyzer import identify_hotspots
    
    graph = create_test_graph()
    
    hotspots = identify_hotspots(graph, top_n=5)
    assert len(hotspots) <= 5
    assert all(h.score >= 0 for h in hotspots)
    # Hotspots should be sorted by score descending
    for i in range(len(hotspots) - 1):
        assert hotspots[i].score >= hotspots[i+1].score
    print(f"  ✓ Top hotspots: {[(h.file_path, h.score) for h in hotspots[:3]]}")


def run_all():
    """Run all graph analyzer tests."""
    print("\n[Graph Analyzer] Running tests...")
    test_find_circular_dependencies()
    test_blast_radius()
    test_transitive_dependencies()
    test_shortest_path()
    test_coupling_metrics()
    test_hotspots()
    print("[Graph Analyzer] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
