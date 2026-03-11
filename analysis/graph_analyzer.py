"""
Graph Analyzer
==============

Performs analysis algorithms on the dependency graph.

This module acts as a thin dispatcher, importing and re-exporting
algorithms from the analysis/algorithms/ subpackage.

This module provides various graph algorithms for analyzing code dependencies:

1. **Circular Dependencies**: Detect import cycles using Tarjan's algorithm
2. **Blast Radius**: Calculate impact of changing a file
3. **Transitive Dependencies**: Find all direct and indirect dependencies
4. **Shortest Path**: Find the import chain between two files
5. **Coupling Metrics**: Measure file stability and coupling
6. **Hotspot Detection**: Identify problematic highly-connected files

These analyses help developers understand:
- Which files are risky to modify
- Where architecture could be improved
- How changes propagate through the codebase

Usage:
    from analysis.graph_analyzer import (
        find_circular_dependencies,
        calculate_blast_radius,
        identify_hotspots
    )
    
    cycles = find_circular_dependencies(graph)
    blast = calculate_blast_radius(graph, ["utils.py"])
    hotspots = identify_hotspots(graph, top_n=10)

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

# Re-export all algorithms from the algorithms subpackage
from analysis.algorithms.circular_deps import find_circular_dependencies
from analysis.algorithms.blast_radius import calculate_blast_radius
from analysis.algorithms.transitive_deps import (
    get_transitive_dependents,
    get_transitive_dependencies,
)
from analysis.algorithms.shortest_path import find_shortest_path
from analysis.algorithms.coupling_metrics import calculate_coupling
from analysis.algorithms.hotspots import identify_hotspots

__all__ = [
    "find_circular_dependencies",
    "calculate_blast_radius",
    "get_transitive_dependents",
    "get_transitive_dependencies",
    "find_shortest_path",
    "calculate_coupling",
    "identify_hotspots",
]
