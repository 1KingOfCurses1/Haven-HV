"""
Graph Analyzer
==============

Performs analysis algorithms on the dependency graph.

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

from collections import deque
from typing import Optional

from models.graph import (
    DependencyGraph, BlastRadiusResult, CouplingMetrics, Hotspot
)


# =============================================================================
# CIRCULAR DEPENDENCY DETECTION
# =============================================================================

def find_circular_dependencies(graph: DependencyGraph) -> list[list[str]]:
    """
    Find all circular dependencies (cycles) in the graph.
    
    Uses Tarjan's strongly connected components (SCC) algorithm.
    A cycle means files import each other directly or indirectly:
        A -> B -> C -> A (A imports B, B imports C, C imports A)
    
    Circular dependencies are problematic because:
    - They make code harder to understand
    - They can cause import order issues
    - They indicate tight coupling
    
    Args:
        graph: The DependencyGraph to analyze
    
    Returns:
        List of cycles, where each cycle is a list of file IDs.
        The first and last element are the same to show it's a cycle.
    
    Example:
        >>> cycles = find_circular_dependencies(graph)
        >>> for cycle in cycles:
        ...     print(" -> ".join(cycle))
        file_a -> file_b -> file_c -> file_a
    
    Algorithm: Tarjan's SCC (O(V + E) time complexity)
    """
    # Build adjacency list: node -> [nodes it imports]
    adj: dict[str, list[str]] = {}
    for node in graph.nodes:
        adj[node.file_id] = []
    for edge in graph.edges:
        if edge.source_id in adj:
            adj[edge.source_id].append(edge.target_id)
    
    # Tarjan's algorithm state
    index_counter = [0]       # Mutable counter for discovery time
    stack = []                # Current path being explored
    lowlinks = {}             # Lowest reachable index
    index = {}                # Discovery index
    on_stack = {}             # Whether node is on current stack
    cycles = []               # Result: list of cycles found
    
    def strongconnect(node: str):
        """DFS visit for Tarjan's algorithm."""
        # Set discovery index and lowlink
        index[node] = index_counter[0]
        lowlinks[node] = index_counter[0]
        index_counter[0] += 1
        stack.append(node)
        on_stack[node] = True
        
        # Visit all successors (nodes this imports)
        for successor in adj.get(node, []):
            if successor not in index:
                # Successor not visited; recurse
                strongconnect(successor)
                lowlinks[node] = min(lowlinks[node], lowlinks[successor])
            elif on_stack.get(successor, False):
                # Successor is on stack -> back edge (cycle!)
                lowlinks[node] = min(lowlinks[node], index[successor])
        
        # If node is root of an SCC (lowlink equals index)
        if lowlinks[node] == index[node]:
            # Pop the SCC from stack
            scc = []
            while True:
                successor = stack.pop()
                on_stack[successor] = False
                scc.append(successor)
                if successor == node:
                    break
            
            # Only report SCCs with more than one node (actual cycles)
            if len(scc) > 1:
                # Add start node at end to show it's a cycle
                scc.append(scc[0])
                cycles.append(scc)
    
    # Run on all nodes (handles disconnected components)
    for node in adj:
        if node not in index:
            strongconnect(node)
    
    return cycles


# =============================================================================
# BLAST RADIUS ANALYSIS
# =============================================================================

def calculate_blast_radius(
    graph: DependencyGraph, 
    file_ids: list[str]
) -> BlastRadiusResult:
    """
    Calculate how many files would be affected by changing the given files.
    
    Blast radius is the "danger zone" of a modification. If you change
    a file, all its dependents (files that import it) might be affected.
    
    This uses BFS to find all transitive dependents and calculates:
    - Direct dependents: Files that directly import the target
    - Transitive dependents: All files affected (including indirect)
    - Depth: Maximum chain length
    - Score: Normalized 1-10 impact score
    
    Args:
        graph: The DependencyGraph to analyze
        file_ids: List of file IDs to calculate blast radius for
    
    Returns:
        BlastRadiusResult with affected files and metrics
    
    Example:
        >>> result = calculate_blast_radius(graph, ["utils.py"])
        >>> print(f"Changing utils.py affects {result.transitive_dependents} files")
        >>> print(f"Impact score: {result.score}/10")
    """
    if not file_ids:
        return BlastRadiusResult()
    
    # Collect all affected files across input files
    affected = set()
    direct = set()
    max_depth = 0
    
    for file_id in file_ids:
        dependents, depth = _get_dependents_with_depth(graph, file_id)
        
        # First level dependents are direct
        for dep_id, dep_depth in dependents.items():
            if dep_depth == 1:
                direct.add(dep_id)
        
        affected.update(dependents.keys())
        max_depth = max(max_depth, depth)
    
    # Calculate normalized score (1-10)
    total_files = len(graph.nodes)
    if total_files == 0:
        score = 1
    else:
        percentage = len(affected) / total_files
        # Scale to 1-10: 0% = 1, 100% = 10
        score = min(10, max(1, int(percentage * 10) + 1))
    
    return BlastRadiusResult(
        affected_files=list(affected),
        direct_dependents=len(direct),
        transitive_dependents=len(affected),
        depth=max_depth,
        score=score
    )


def _get_dependents_with_depth(
    graph: DependencyGraph, 
    file_id: str
) -> tuple[dict[str, int], int]:
    """
    Find all files that depend on the given file, with their depth.
    
    Uses BFS on the reverse graph (following who imports this file).
    
    Args:
        graph: The dependency graph
        file_id: File to find dependents for
    
    Returns:
        Tuple of (dependents dict mapping file_id -> depth, max_depth)
    """
    # Build reverse adjacency: node -> [nodes that import it]
    reverse_adj: dict[str, list[str]] = {}
    for node in graph.nodes:
        reverse_adj[node.file_id] = []
    for edge in graph.edges:
        if edge.target_id in reverse_adj:
            reverse_adj[edge.target_id].append(edge.source_id)
    
    # BFS to find all dependents with their depth
    visited: dict[str, int] = {}  # file_id -> depth
    queue = deque([(file_id, 0)])
    max_depth = 0
    
    while queue:
        current, depth = queue.popleft()
        
        for dependent in reverse_adj.get(current, []):
            if dependent not in visited:
                visited[dependent] = depth + 1
                max_depth = max(max_depth, depth + 1)
                queue.append((dependent, depth + 1))
    
    return visited, max_depth


# =============================================================================
# TRANSITIVE DEPENDENCY TRAVERSAL
# =============================================================================

def get_transitive_dependents(graph: DependencyGraph, file_id: str) -> list[str]:
    """
    Get all files that directly or indirectly import the given file.
    
    This answers: "Who uses this file?"
    
    Args:
        graph: The dependency graph
        file_id: File to find dependents for
    
    Returns:
        List of file IDs that depend on the given file
    
    Example:
        >>> dependents = get_transitive_dependents(graph, "utils.py")
        >>> print(f"{len(dependents)} files use utils.py")
    """
    dependents, _ = _get_dependents_with_depth(graph, file_id)
    return list(dependents.keys())


def get_transitive_dependencies(graph: DependencyGraph, file_id: str) -> list[str]:
    """
    Get all files that the given file directly or indirectly imports.
    
    This answers: "What does this file need?"
    
    Args:
        graph: The dependency graph
        file_id: File to find dependencies for
    
    Returns:
        List of file IDs that the given file depends on
    
    Example:
        >>> deps = get_transitive_dependencies(graph, "main.py")
        >>> print(f"main.py needs {len(deps)} files to run")
    """
    # Build adjacency list: node -> [nodes it imports]
    adj: dict[str, list[str]] = {}
    for node in graph.nodes:
        adj[node.file_id] = []
    for edge in graph.edges:
        if edge.source_id in adj:
            adj[edge.source_id].append(edge.target_id)
    
    # BFS to find all dependencies
    visited = set()
    queue = deque([file_id])
    
    while queue:
        current = queue.popleft()
        
        for dependency in adj.get(current, []):
            if dependency not in visited:
                visited.add(dependency)
                queue.append(dependency)
    
    return list(visited)


# =============================================================================
# SHORTEST PATH
# =============================================================================

def find_shortest_path(
    graph: DependencyGraph, 
    from_id: str, 
    to_id: str
) -> list[str]:
    """
    Find the shortest import chain from one file to another.
    
    This answers: "How does file A use file B?"
    
    Uses BFS since all edges have equal weight.
    
    Args:
        graph: The dependency graph
        from_id: Starting file ID
        to_id: Target file ID
    
    Returns:
        List of file IDs representing the path, or empty list if no path exists.
        Path includes both start and end.
    
    Example:
        >>> path = find_shortest_path(graph, "main.py", "database.py")
        >>> print(" -> ".join(path))
        main.py -> api.py -> database.py
    """
    # Handle trivial case
    if from_id == to_id:
        return [from_id]
    
    # Build adjacency list
    adj: dict[str, list[str]] = {}
    for node in graph.nodes:
        adj[node.file_id] = []
    for edge in graph.edges:
        if edge.source_id in adj:
            adj[edge.source_id].append(edge.target_id)
    
    # BFS to find shortest path
    visited = {from_id}
    queue = deque([(from_id, [from_id])])  # (current_node, path_so_far)
    
    while queue:
        current, path = queue.popleft()
        
        for neighbor in adj.get(current, []):
            if neighbor == to_id:
                return path + [neighbor]  # Found it!
            
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, path + [neighbor]))
    
    return []  # No path exists


# =============================================================================
# COUPLING METRICS
# =============================================================================

def calculate_coupling(graph: DependencyGraph, file_id: str) -> CouplingMetrics:
    """
    Calculate coupling metrics for a file.
    
    Based on Robert Martin's stability metrics:
    - Afferent coupling (Ca): Files that depend on this file
    - Efferent coupling (Ce): Files this file depends on
    - Instability (I): Ce / (Ca + Ce)
    
    Instability interpretation:
    - I = 0: Maximally stable (many dependents, no dependencies)
    - I = 1: Maximally unstable (no dependents, many dependencies)
    - I = 0.5: Balanced
    
    Stable files are hard to change (many dependents will break).
    Unstable files are easy to change but may be fragile.
    
    Args:
        graph: The dependency graph
        file_id: File to calculate metrics for
    
    Returns:
        CouplingMetrics with afferent, efferent, and instability
    
    Example:
        >>> metrics = calculate_coupling(graph, "utils.py")
        >>> print(f"Stability: {1 - metrics.instability:.2f}")
    """
    afferent = 0  # Files that depend on this (incoming edges)
    efferent = 0  # Files this depends on (outgoing edges)
    
    for edge in graph.edges:
        if edge.target_id == file_id:
            afferent += 1
        if edge.source_id == file_id:
            efferent += 1
    
    # Calculate instability (avoid division by zero)
    total = afferent + efferent
    instability = efferent / total if total > 0 else 0.0
    
    return CouplingMetrics(
        afferent=afferent,
        efferent=efferent,
        instability=instability
    )


# =============================================================================
# HOTSPOT DETECTION
# =============================================================================

def identify_hotspots(
    graph: DependencyGraph, 
    top_n: int = 10
) -> list[Hotspot]:
    """
    Identify the most problematic or highly-connected files.
    
    Hotspots are files that may need refactoring attention due to:
    - High connectivity (many imports/importers)
    - Participation in circular dependencies
    
    The hotspot score is calculated as:
        score = in_degree + out_degree + (cycle_participation * 3)
    
    Cycle participation is weighted more heavily because circular
    dependencies are particularly problematic.
    
    Args:
        graph: The dependency graph
        top_n: Number of top hotspots to return
    
    Returns:
        List of Hotspot objects sorted by score (highest first)
    
    Example:
        >>> hotspots = identify_hotspots(graph, top_n=5)
        >>> for h in hotspots:
        ...     print(f"{h.file_path}: score={h.score}")
    """
    # First, find all cycles to count participation
    cycles = find_circular_dependencies(graph)
    
    # Count how many cycles each file participates in
    cycle_counts: dict[str, int] = {}
    for cycle in cycles:
        for file_id in cycle:
            cycle_counts[file_id] = cycle_counts.get(file_id, 0) + 1
    
    # Build file_id to path mapping for display
    file_id_to_path: dict[str, str] = {}
    for node in graph.nodes:
        file_id_to_path[node.file_id] = node.label
    
    # Calculate hotspot score for each node
    hotspots = []
    for node in graph.nodes:
        in_deg = node.metrics.in_degree
        out_deg = node.metrics.out_degree
        cycle_part = cycle_counts.get(node.file_id, 0)
        
        # Calculate weighted score
        # Cycle participation is weighted 3x because it's more problematic
        score = in_deg + out_deg + (cycle_part * 3)
        
        hotspot = Hotspot(
            file_id=node.file_id,
            file_path=file_id_to_path.get(node.file_id, ""),
            score=score,
            in_degree=in_deg,
            out_degree=out_deg,
            cycle_participation=cycle_part
        )
        hotspots.append(hotspot)
    
    # Sort by score descending and return top N
    hotspots.sort(key=lambda h: h.score, reverse=True)
    return hotspots[:top_n]