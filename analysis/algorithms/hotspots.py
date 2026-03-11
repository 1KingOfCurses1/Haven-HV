"""
Hotspot Detection
=================

Identifies the most problematic or highly-connected files in a codebase.

Hotspots are files that may need refactoring attention due to:
- High connectivity (many imports/importers)
- Participation in circular dependencies

The hotspot score is calculated as:
    score = in_degree + out_degree + (cycle_participation * 3)

Cycle participation is weighted more heavily because circular
dependencies are particularly problematic.

Usage:
    from analysis.algorithms.hotspots import identify_hotspots
    
    hotspots = identify_hotspots(graph, top_n=5)
    for h in hotspots:
        print(f"{h.file_path}: score={h.score}")
"""

from models.graph import DependencyGraph, Hotspot

from .circular_deps import find_circular_dependencies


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
