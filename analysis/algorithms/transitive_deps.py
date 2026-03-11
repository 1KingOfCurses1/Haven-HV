"""
Transitive Dependency Traversal
================================

Finds all direct and indirect dependencies for a file.

Usage:
    from analysis.algorithms.transitive_deps import (
        get_transitive_dependents,
        get_transitive_dependencies
    )
    
    # Who uses this file?
    dependents = get_transitive_dependents(graph, "utils.py")
    
    # What does this file need?
    deps = get_transitive_dependencies(graph, "main.py")
"""

from collections import deque

from models.graph import DependencyGraph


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
