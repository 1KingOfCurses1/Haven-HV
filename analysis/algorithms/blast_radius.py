"""
Blast Radius Analysis
=====================

Calculates how many files would be affected by changing a given file.

Blast radius is the "danger zone" of a modification. If you change
a file, all its dependents (files that import it) might be affected.

This uses BFS to find all transitive dependents and calculates:
- Direct dependents: Files that directly import the target
- Transitive dependents: All files affected (including indirect)
- Depth: Maximum chain length
- Score: Normalized 1-10 impact score

Usage:
    from analysis.algorithms.blast_radius import calculate_blast_radius
    
    result = calculate_blast_radius(graph, ["utils.py"])
    print(f"Changing utils.py affects {result.transitive_dependents} files")
    print(f"Impact score: {result.score}/10")
"""

from collections import deque

from models.graph import DependencyGraph, BlastRadiusResult


def calculate_blast_radius(
    graph: DependencyGraph, 
    file_ids: list[str]
) -> BlastRadiusResult:
    """
    Calculate how many files would be affected by changing the given files.
    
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
