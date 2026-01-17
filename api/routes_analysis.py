"""
Analysis Routes
================

API endpoints for graph and diagram retrieval.

This module provides the REST API for accessing analysis results:
- Get dependency graph as JSON
- Generate Mermaid diagrams for visualization
- Get detected modules/clusters

These endpoints provide read-only access to the analysis
results generated during repository processing.

ENDPOINTS:
    GET /repos/{id}/graph   - Get dependency graph
    GET /repos/{id}/diagram - Get Mermaid diagram
    GET /repos/{id}/modules - Get detected modules

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

# FIXED: Don't use path params in router prefix
router = APIRouter(tags=["analysis"])


# =============================================================================
# Request/Response Models
# =============================================================================

class NodeMetricsResponse(BaseModel):
    """Node connectivity metrics."""
    in_degree: int
    out_degree: int


class GraphNodeResponse(BaseModel):
    """Node in the dependency graph."""
    id: str
    file_id: str
    label: str
    type: str
    metrics: NodeMetricsResponse


class GraphEdgeResponse(BaseModel):
    """Edge in the dependency graph."""
    id: str
    source_id: str
    target_id: str
    type: str


class ModuleResponse(BaseModel):
    """Detected module/cluster."""
    id: str
    name: str
    file_ids: list[str]
    type: str


class GraphResponse(BaseModel):
    """Complete dependency graph."""
    repo_id: str
    nodes: list[GraphNodeResponse]
    edges: list[GraphEdgeResponse]
    entry_points: list[str]
    modules: list[ModuleResponse]


class DiagramResponse(BaseModel):
    """Mermaid diagram response."""
    mermaid: str
    node_count: int
    edge_count: int


class ModuleListResponse(BaseModel):
    """List of modules."""
    modules: list[ModuleResponse]
    total: int


# =============================================================================
# Endpoints
# =============================================================================

@router.get("/repos/{repo_id}/graph")
async def get_dependency_graph(repo_id: str) -> GraphResponse:
    """
    Get the full dependency graph for a repository.
    
    The graph includes:
    - Nodes: Files in the repository with connectivity metrics
    - Edges: Import relationships between files
    - Entry points: Files not imported by others
    - Modules: Detected logical groupings
    """
    from core.orchestrator import orchestrator
    
    graph = await orchestrator.get_dependency_graph(repo_id)
    if not graph:
        raise HTTPException(
            status_code=404,
            detail="Graph not found. Repository may not be analyzed yet."
        )
    
    return GraphResponse(
        repo_id=graph.repo_id,
        nodes=[
            GraphNodeResponse(
                id=n.id,
                file_id=n.file_id,
                label=n.label,
                type=n.type.value if hasattr(n.type, 'value') else n.type,
                metrics=NodeMetricsResponse(
                    in_degree=n.metrics.in_degree,
                    out_degree=n.metrics.out_degree
                )
            )
            for n in graph.nodes
        ],
        edges=[
            GraphEdgeResponse(
                id=e.id,
                source_id=e.source_id,
                target_id=e.target_id,
                type=e.type.value if hasattr(e.type, 'value') else e.type
            )
            for e in graph.edges
        ],
        entry_points=graph.entry_points,
        modules=[
            ModuleResponse(
                id=m.id,
                name=m.name,
                file_ids=m.file_ids,
                type=m.type.value if hasattr(m.type, 'value') else m.type
            )
            for m in graph.modules
        ]
    )


@router.get("/repos/{repo_id}/diagram")
async def get_mermaid_diagram(
    repo_id: str,
    direction: str = Query("TD", description="Diagram direction: TD, LR, BT, RL"),
    max_nodes: int = Query(50, description="Max nodes before clustering"),
    group_by_module: bool = Query(True, description="Group nodes by module")
) -> DiagramResponse:
    """
    Generate a Mermaid diagram for visualization.
    
    The diagram shows the dependency structure of the codebase.
    Can be rendered in any Mermaid-compatible viewer or documentation.
    
    Direction options:
    - TD: Top to Down
    - LR: Left to Right
    - BT: Bottom to Top
    - RL: Right to Left
    """
    from core.orchestrator import orchestrator
    
    # Validate direction
    valid_directions = ["TD", "LR", "BT", "RL"]
    if direction.upper() not in valid_directions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid direction. Must be one of: {valid_directions}"
        )
    
    mermaid = await orchestrator.get_mermaid_diagram(
        repo_id,
        direction=direction.upper(),
        max_nodes=max_nodes,
        group_by_module=group_by_module
    )
    
    if not mermaid:
        raise HTTPException(
            status_code=404,
            detail="Diagram not available. Repository may not be analyzed yet."
        )
    
    # Count nodes and edges in the diagram
    node_count = mermaid.count("[")
    edge_count = mermaid.count("-->")
    
    return DiagramResponse(
        mermaid=mermaid,
        node_count=node_count,
        edge_count=edge_count
    )


@router.get("/repos/{repo_id}/modules")
async def get_modules(repo_id: str) -> ModuleListResponse:
    """
    Get detected modules/clusters in the repository.
    
    Modules are logical groupings of related files,
    detected from the directory structure and import patterns.
    """
    from core.orchestrator import orchestrator
    
    graph = await orchestrator.get_dependency_graph(repo_id)
    if not graph:
        raise HTTPException(
            status_code=404,
            detail="Modules not available. Repository may not be analyzed yet."
        )
    
    return ModuleListResponse(
        modules=[
            ModuleResponse(
                id=m.id,
                name=m.name,
                file_ids=m.file_ids,
                type=m.type.value if hasattr(m.type, 'value') else m.type
            )
            for m in graph.modules
        ],
        total=len(graph.modules)
    )