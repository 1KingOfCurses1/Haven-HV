"""
Circular Dependency Detection
=============================

Detects import cycles using Tarjan's strongly connected components (SCC) algorithm.

A cycle means files import each other directly or indirectly:
    A -> B -> C -> A (A imports B, B imports C, C imports A)

Circular dependencies are problematic because:
- They make code harder to understand
- They can cause import order issues
- They indicate tight coupling

Usage:
    from analysis.algorithms.circular_deps import find_circular_dependencies
    
    cycles = find_circular_dependencies(graph)
    for cycle in cycles:
        print(" -> ".join(cycle))

Algorithm: Tarjan's SCC (O(V + E) time complexity)
"""

from typing import Optional

from models.graph import DependencyGraph


def find_circular_dependencies(graph: DependencyGraph) -> list[list[str]]:
    """
    Find all circular dependencies (cycles) in the graph.
    
    Uses Tarjan's strongly connected components (SCC) algorithm.
    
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
