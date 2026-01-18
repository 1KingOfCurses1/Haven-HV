"""
Test Graph Models
==================

Unit tests for graph data structures in models/graph.py.

Tests the following classes:
- GraphNode: Represents a file in the dependency graph
- GraphEdge: Represents an import relationship
- Module: Represents a logical grouping of files
- DependencyGraph: Complete graph for a repository
- BlastRadiusResult: Impact analysis results
- CouplingMetrics: File coupling measurements
- Hotspot: Problematic file identification

All tests verify model creation and property access.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_graph_node():
    """Test GraphNode model creation and properties."""
    from models.graph import GraphNode, NodeType, NodeMetrics
    
    node = GraphNode(
        file_id="file1",
        label="main.py",
        type=NodeType.FILE,
        metrics=NodeMetrics(in_degree=2, out_degree=3)
    )
    assert node.file_id == "file1"
    assert node.label == "main.py"
    assert node.type == NodeType.FILE
    assert node.metrics.in_degree == 2
    assert node.metrics.out_degree == 3
    print("  ✓ GraphNode creation and properties")


def test_graph_edge():
    """Test GraphEdge model creation and properties."""
    from models.graph import GraphEdge, EdgeType
    
    edge = GraphEdge(
        source_id="file1",
        target_id="file2",
        type=EdgeType.IMPORTS
    )
    assert edge.source_id == "file1"
    assert edge.target_id == "file2"
    assert edge.type == EdgeType.IMPORTS
    print("  ✓ GraphEdge creation and properties")


def test_module():
    """Test Module model creation and properties."""
    from models.graph import Module, ModuleType
    
    module = Module(
        name="utils",
        file_ids=["f1", "f2", "f3"],
        type=ModuleType.UTILITY
    )
    assert module.name == "utils"
    assert len(module.file_ids) == 3
    assert module.type == ModuleType.UTILITY
    print("  ✓ Module creation and properties")


def test_dependency_graph():
    """Test DependencyGraph model creation and properties."""
    from models.graph import DependencyGraph, GraphNode, GraphEdge, Module
    
    graph = DependencyGraph(
        repo_id="test-repo",
        nodes=[GraphNode(file_id="f1", label="a.py")],
        edges=[GraphEdge(source_id="f1", target_id="f2")],
        entry_points=["f1"],
        modules=[Module(name="core", file_ids=["f1"])]
    )
    assert graph.repo_id == "test-repo"
    assert len(graph.nodes) == 1
    assert len(graph.edges) == 1
    assert len(graph.entry_points) == 1
    print("  ✓ DependencyGraph creation and properties")


def test_blast_radius_result():
    """Test BlastRadiusResult model creation."""
    from models.graph import BlastRadiusResult
    
    result = BlastRadiusResult(
        affected_files=["f1", "f2", "f3"],
        direct_dependents=2,
        transitive_dependents=3,
        depth=2,
        score=7
    )
    assert len(result.affected_files) == 3
    assert result.score == 7
    print("  ✓ BlastRadiusResult creation")


def test_coupling_metrics():
    """Test CouplingMetrics model creation."""
    from models.graph import CouplingMetrics
    
    metrics = CouplingMetrics(afferent=5, efferent=3, instability=0.375)
    assert metrics.afferent == 5
    assert metrics.efferent == 3
    assert metrics.instability == 0.375
    print("  ✓ CouplingMetrics creation")


def test_hotspot():
    """Test Hotspot model creation."""
    from models.graph import Hotspot
    
    hotspot = Hotspot(
        file_id="f1",
        file_path="main.py",
        score=15.0,
        in_degree=5,
        out_degree=8,
        cycle_participation=2
    )
    assert hotspot.score == 15.0
    print("  ✓ Hotspot creation")


def run_all():
    """Run all graph model tests."""
    print("\n[Graph Models] Running tests...")
    test_graph_node()
    test_graph_edge()
    test_module()
    test_dependency_graph()
    test_blast_radius_result()
    test_coupling_metrics()
    test_hotspot()
    print("[Graph Models] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
