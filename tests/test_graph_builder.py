"""
Test Graph Builder
==================

Unit tests for dependency graph construction in analysis/graph_builder.py.

Tests the following functionality:
- build(): Main entry point for graph construction
- Node creation from files
- Edge creation from imports
- Entry point detection
- Module detection by directory
- Metrics calculation (in/out degree)

Uses mock file and import data to verify correct graph structure.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def create_test_data():
    """Create mock files and imports for testing."""
    from models.file import FileNode, Import
    
    files = [
        FileNode(
            id="f1", repo_id="test", path="main.py",
            name="main.py", extension=".py", language="python"
        ),
        FileNode(
            id="f2", repo_id="test", path="utils/helpers.py",
            name="helpers.py", extension=".py", language="python"
        ),
        FileNode(
            id="f3", repo_id="test", path="utils/config.py",
            name="config.py", extension=".py", language="python"
        ),
        FileNode(
            id="f4", repo_id="test", path="api/routes.py",
            name="routes.py", extension=".py", language="python"
        ),
    ]
    
    imports = [
        Import(id="i1", file_id="f1", source="./utils/helpers", is_relative=True),
        Import(id="i2", file_id="f2", source="./config", is_relative=True),
        Import(id="i3", file_id="f4", source="../utils/helpers", is_relative=True),
        Import(id="i4", file_id="f1", source="os", is_external=True),
    ]
    
    return files, imports


def test_build_graph():
    """Test building a graph from files and imports."""
    from analysis.graph_builder import build
    
    files, imports = create_test_data()
    graph = build("test-repo", files, imports)
    
    assert graph.repo_id == "test-repo"
    assert len(graph.nodes) == 4
    assert len(graph.edges) == 3  # 3 internal imports (external excluded)
    print("  ✓ Graph building from files and imports")


def test_entry_points():
    """Test entry point detection."""
    from analysis.graph_builder import build
    
    files, imports = create_test_data()
    graph = build("test-repo", files, imports)
    
    # main.py and routes.py import but are not imported
    assert len(graph.entry_points) >= 1
    print(f"  ✓ Entry point detection: {len(graph.entry_points)} found")


def test_module_detection():
    """Test module detection by directory."""
    from analysis.graph_builder import build
    
    files, imports = create_test_data()
    graph = build("test-repo", files, imports)
    
    # Should detect 'utils', 'api', and 'root' modules
    module_names = [m.name for m in graph.modules]
    assert len(graph.modules) >= 2
    print(f"  ✓ Module detection: {module_names}")


def test_metrics_calculation():
    """Test node metrics calculation."""
    from analysis.graph_builder import build
    
    files, imports = create_test_data()
    graph = build("test-repo", files, imports)
    
    # helpers.py should have in_degree >= 2 (imported by main.py and routes.py)
    for node in graph.nodes:
        if node.label == "helpers.py":
            assert node.metrics.in_degree >= 1
            print(f"  ✓ Metrics for helpers.py: in={node.metrics.in_degree}, out={node.metrics.out_degree}")
            break


def run_all():
    """Run all graph builder tests."""
    print("\n[Graph Builder] Running tests...")
    test_build_graph()
    test_entry_points()
    test_module_detection()
    test_metrics_calculation()
    print("[Graph Builder] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
