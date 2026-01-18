"""
Graph Store
===========

Stores and retrieves dependency graphs using MongoDB.

This module provides persistence for DependencyGraph objects, enabling
graphs to be saved between sessions and shared across the application.

STORAGE STRATEGY:
-----------------
- Each repository's graph is stored as a document in the 'graphs' collection
- Full graph data is stored as embedded documents

FUNCTIONS:
----------
- save_graph(): Persists a DependencyGraph to MongoDB
- get_graph(): Loads a DependencyGraph from MongoDB
- delete_graph(): Removes a graph from storage
- update_graph(): Partial update of graph properties
- list_graphs(): Returns all stored repository IDs

USAGE EXAMPLE:
--------------
    from storage.graph_store import save_graph, get_graph
    
    # Save a graph
    await save_graph(my_graph)
    
    # Load it later
    graph = await get_graph("my-repo-id")

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional

from models.graph import (
    DependencyGraph, GraphNode, GraphEdge, Module,
    NodeType, EdgeType, ModuleType, NodeMetrics
)
from storage.mongodb import get_collection


async def save_graph(graph: DependencyGraph) -> None:
    """
    Saves dependency graph for a repository.
    Serializes to document format for storage.
    Overwrites existing graph for same repo.
    """
    graphs = get_collection("graphs")
    
    # Serialize graph to document
    graph_doc = _serialize_graph(graph)
    graph_doc["_id"] = graph.repo_id
    
    # Upsert the graph
    await graphs.replace_one(
        {"_id": graph.repo_id},
        graph_doc,
        upsert=True
    )


async def get_graph(repo_id: str) -> Optional[DependencyGraph]:
    """
    Returns dependency graph for repository.
    Deserializes from document storage.
    Returns None if no graph exists.
    """
    graphs = get_collection("graphs")
    
    doc = await graphs.find_one({"_id": repo_id})
    if not doc:
        return None
    
    try:
        return _deserialize_graph(doc)
    except Exception as e:
        print(f"Error loading graph: {e}")
        return None


async def delete_graph(repo_id: str) -> bool:
    """
    Deletes graph for repository.
    Returns True if deleted, False if not found.
    """
    graphs = get_collection("graphs")
    result = await graphs.delete_one({"_id": repo_id})
    return result.deleted_count > 0


async def update_graph(repo_id: str, updates: dict) -> Optional[DependencyGraph]:
    """
    Partially updates graph data.
    Useful for incremental updates.
    """
    graph = await get_graph(repo_id)
    if not graph:
        return None
    
    # Apply updates
    if "nodes" in updates:
        graph.nodes = updates["nodes"]
    if "edges" in updates:
        graph.edges = updates["edges"]
    if "entry_points" in updates:
        graph.entry_points = updates["entry_points"]
    if "modules" in updates:
        graph.modules = updates["modules"]
    
    await save_graph(graph)
    return graph


async def list_graphs() -> list[str]:
    """
    Returns list of repo IDs that have stored graphs.
    """
    graphs = get_collection("graphs")
    
    cursor = graphs.find({}, {"_id": 1})
    result = []
    async for doc in cursor:
        result.append(doc["_id"])
    
    return result


def _serialize_graph(graph: DependencyGraph) -> dict:
    """Convert graph to document format."""
    return {
        "repo_id": graph.repo_id,
        "nodes": [
            {
                "id": n.id,
                "file_id": n.file_id,
                "label": n.label,
                "type": n.type.value,
                "metrics": {
                    "in_degree": n.metrics.in_degree,
                    "out_degree": n.metrics.out_degree
                }
            }
            for n in graph.nodes
        ],
        "edges": [
            {
                "id": e.id,
                "source_id": e.source_id,
                "target_id": e.target_id,
                "type": e.type.value
            }
            for e in graph.edges
        ],
        "entry_points": graph.entry_points,
        "modules": [
            {
                "id": m.id,
                "name": m.name,
                "file_ids": m.file_ids,
                "type": m.type.value
            }
            for m in graph.modules
        ]
    }


def _deserialize_graph(data: dict) -> DependencyGraph:
    """Convert document back to DependencyGraph."""
    nodes = [
        GraphNode(
            id=n["id"],
            file_id=n["file_id"],
            label=n["label"],
            type=NodeType(n["type"]),
            metrics=NodeMetrics(
                in_degree=n["metrics"]["in_degree"],
                out_degree=n["metrics"]["out_degree"]
            )
        )
        for n in data.get("nodes", [])
    ]
    
    edges = [
        GraphEdge(
            id=e["id"],
            source_id=e["source_id"],
            target_id=e["target_id"],
            type=EdgeType(e["type"])
        )
        for e in data.get("edges", [])
    ]
    
    modules = [
        Module(
            id=m["id"],
            name=m["name"],
            file_ids=m["file_ids"],
            type=ModuleType(m["type"])
        )
        for m in data.get("modules", [])
    ]
    
    return DependencyGraph(
        repo_id=data.get("repo_id", data.get("_id")),
        nodes=nodes,
        edges=edges,
        entry_points=data.get("entry_points", []),
        modules=modules
    )