"""
Coupling Metrics Calculation
=============================

Calculates coupling metrics for files based on Robert Martin's stability metrics:
- Afferent coupling (Ca): Files that depend on this file
- Efferent coupling (Ce): Files this file depends on
- Instability (I): Ce / (Ca + Ce)

Instability interpretation:
- I = 0: Maximally stable (many dependents, no dependencies)
- I = 1: Maximally unstable (no dependents, many dependencies)
- I = 0.5: Balanced

Stable files are hard to change (many dependents will break).
Unstable files are easy to change but may be fragile.

Usage:
    from analysis.algorithms.coupling_metrics import calculate_coupling
    
    metrics = calculate_coupling(graph, "utils.py")
    print(f"Stability: {1 - metrics.instability:.2f}")
"""

from models.graph import DependencyGraph, CouplingMetrics


def calculate_coupling(graph: DependencyGraph, file_id: str) -> CouplingMetrics:
    """
    Calculate coupling metrics for a file.
    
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
