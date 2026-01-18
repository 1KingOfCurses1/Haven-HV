"""
Test Mermaid Generator
======================

Unit tests for Mermaid diagram generation in analysis/mermaid_generator.py.

Tests the following functionality:
- generate_simple(): Basic diagram without grouping
- generate(): Main entry with auto diagram type selection
- generate_module_diagram(): High-level module view
- _sanitize_id(): Node ID sanitization for Mermaid syntax

Verifies correct Mermaid syntax output for various graph configurations.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_simple_diagram():
    """Test simple diagram generation."""
    from models.graph import DependencyGraph, GraphNode, GraphEdge, Module
    from analysis.mermaid_generator import generate_simple
    
    graph = DependencyGraph(
        repo_id="test",
        nodes=[
            GraphNode(file_id="f1", label="main.py"),
            GraphNode(file_id="f2", label="utils.py"),
        ],
        edges=[GraphEdge(source_id="f1", target_id="f2")],
        entry_points=["f1"],
        modules=[]
    )
    
    mermaid = generate_simple(graph)
    assert "graph TD" in mermaid
    assert "main" in mermaid
    assert "utils" in mermaid
    assert "-->" in mermaid
    print("  ✓ Simple diagram generation")


def test_grouped_diagram():
    """Test grouped diagram with subgraphs."""
    from models.graph import DependencyGraph, GraphNode, GraphEdge, Module, ModuleType
    from analysis.mermaid_generator import generate, DiagramOptions
    
    graph = DependencyGraph(
        repo_id="test",
        nodes=[
            GraphNode(file_id="f1", label="main.py"),
            GraphNode(file_id="f2", label="helpers.py"),
            GraphNode(file_id="f3", label="config.py"),
        ],
        edges=[
            GraphEdge(source_id="f1", target_id="f2"),
            GraphEdge(source_id="f1", target_id="f3"),
        ],
        entry_points=["f1"],
        modules=[
            Module(name="utils", file_ids=["f2", "f3"], type=ModuleType.UTILITY),
            Module(name="root", file_ids=["f1"], type=ModuleType.FEATURE),
        ]
    )
    
    options = DiagramOptions(direction="LR", group_by_module=True)
    mermaid = generate(graph, options)
    assert "graph LR" in mermaid
    assert "subgraph" in mermaid
    print("  ✓ Grouped diagram with subgraphs")


def test_module_diagram():
    """Test module-level diagram for large repos."""
    from models.graph import DependencyGraph, GraphNode, GraphEdge, Module, ModuleType
    from analysis.mermaid_generator import generate_module_diagram
    
    # Create many nodes to trigger module-level diagram
    modules = [
        Module(name="api", file_ids=["f1", "f2"], type=ModuleType.API),
        Module(name="core", file_ids=["f3", "f4"], type=ModuleType.FEATURE),
        Module(name="utils", file_ids=["f5"], type=ModuleType.UTILITY),
    ]
    
    graph = DependencyGraph(
        repo_id="test",
        nodes=[GraphNode(file_id=f"f{i}", label=f"file{i}.py") for i in range(1, 6)],
        edges=[GraphEdge(source_id="f1", target_id="f3")],
        entry_points=["f1"],
        modules=modules
    )
    
    mermaid = generate_module_diagram(modules, graph)
    assert "api" in mermaid
    assert "core" in mermaid
    assert "files" in mermaid  # Node label shows file count
    print("  ✓ Module-level diagram for large repos")


def test_special_characters():
    """Test sanitization of special characters."""
    from analysis.mermaid_generator import _sanitize_id
    
    # Test sanitization of special characters
    assert _sanitize_id("my-file.py") == "my_file"
    assert _sanitize_id("path/to/file.ts") == "path_to_file"
    assert _sanitize_id("123start.py") == "f_123start"  # Must start with letter
    print("  ✓ Special character sanitization")


def run_all():
    """Run all mermaid generator tests."""
    print("\n[Mermaid Generator] Running tests...")
    test_simple_diagram()
    test_grouped_diagram()
    test_module_diagram()
    test_special_characters()
    print("[Mermaid Generator] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
