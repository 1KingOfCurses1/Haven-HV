"""
Shortest Path Finding
=====================

Finds the shortest import chain between two files.

This answers: "How does file A use file B?"

Uses BFS since all edges have equal weight.

Usage:
    from analysis.algorithms.shortest_path import find_shortest_path
    
    path = find_shortest_path(graph, "main.py", "database.py")
    print(" -> ".join(path))
    # Output: main.py -> api.py -> database.py
"""

from collections import deque

from models.graph import DependencyGraph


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
