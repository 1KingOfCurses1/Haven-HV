"""
Graph Models
============

Data models for dependency graph structures used in code analysis.

This module provides the core data structures for representing code dependencies
as a directed graph. It includes models for:
- Graph nodes (files in the codebase)
- Graph edges (import relationships between files)
- Modules (logical groupings of related files)
- Analysis results (blast radius, coupling metrics, hotspots)

The graph structure enables various analyses like:
- Detecting circular dependencies
- Calculating impact of code changes (blast radius)
- Identifying highly coupled files (hotspots)
- Generating visual diagrams

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import uuid


# =============================================================================
# ENUMS - Define the types of nodes, edges, and modules
# =============================================================================

class NodeType(str, Enum):
    """
    Types of nodes in the dependency graph.
    
    Attributes:
        FILE: A source code file in the repository
        EXTERNAL: An external dependency (e.g., node_modules, pip packages)
        MODULE: A logical grouping of files (used in high-level diagrams)
    """
    FILE = "file"
    EXTERNAL = "external"
    MODULE = "module"


class EdgeType(str, Enum):
    """
    Types of edges (relationships) in the dependency graph.
    
    Attributes:
        IMPORTS: File A imports File B
        EXPORTS: File A exports symbols used by File B
        CALLS: File A calls functions in File B (runtime relationship)
    """
    IMPORTS = "imports"
    EXPORTS = "exports"
    CALLS = "calls"


class ModuleType(str, Enum):
    """
    Types of detected modules/clusters in the codebase.
    
    Used to categorize logical groupings of files based on their
    directory names and purposes.
    
    Attributes:
        FEATURE: Core feature modules (e.g., auth, payments)
        UTILITY: Helper/utility modules (e.g., utils, helpers, lib)
        CONFIG: Configuration modules (e.g., config, settings)
        TEST: Test modules (e.g., tests, __tests__, spec)
        API: API layer modules (e.g., api, routes, handlers)
    """
    FEATURE = "feature"
    UTILITY = "utility"
    CONFIG = "config"
    TEST = "test"
    API = "api"


# =============================================================================
# METRICS - Data classes for various measurements
# =============================================================================

class NodeMetrics(BaseModel):
    """
    Metrics for a graph node measuring its connectivity.
    
    These metrics help identify important files in the codebase:
    - High in_degree: Many files depend on this (core utility)
    - High out_degree: This file has many dependencies (potential god file)
    
    Attributes:
        in_degree: Number of files that import this file
        out_degree: Number of files this file imports
    """
    in_degree: int = 0
    out_degree: int = 0


class CouplingMetrics(BaseModel):
    """
    Coupling metrics for analyzing file dependencies.
    
    Based on Robert Martin's stability metrics:
    - Afferent coupling (Ca): Incoming dependencies
    - Efferent coupling (Ce): Outgoing dependencies
    - Instability (I): Ce / (Ca + Ce)
    
    Files with high instability (close to 1) are easier to change
    but less stable. Files with low instability are stable but
    harder to change without affecting dependents.
    
    Attributes:
        afferent: Number of files that depend on this (Ca)
        efferent: Number of files this depends on (Ce)
        instability: Ratio indicating how unstable the file is (0-1)
    """
    afferent: int = 0
    efferent: int = 0
    instability: float = 0.0


# =============================================================================
# GRAPH STRUCTURE - Core graph components
# =============================================================================

class GraphNode(BaseModel):
    """
    Represents a node (file) in the dependency graph.
    
    Each node corresponds to a source file in the repository
    and contains metadata for visualization and analysis.
    
    Attributes:
        id: Unique identifier for the node
        file_id: Reference to the FileNode in storage
        label: Display name for visualization (usually filename)
        type: Type of node (file, external, module)
        metrics: Connectivity metrics (in/out degree)
    
    Example:
        node = GraphNode(
            file_id="abc123",
            label="auth.py",
            type=NodeType.FILE,
            metrics=NodeMetrics(in_degree=5, out_degree=3)
        )
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_id: str
    label: str
    type: NodeType = NodeType.FILE
    metrics: NodeMetrics = Field(default_factory=NodeMetrics)


class GraphEdge(BaseModel):
    """
    Represents an edge (import relationship) in the graph.
    
    Edges are directed: source_id imports target_id.
    This means if file A imports file B:
    - source_id = A (the importer)
    - target_id = B (the imported)
    
    Attributes:
        id: Unique identifier for the edge
        source_id: File ID of the importing file
        target_id: File ID of the imported file
        type: Type of relationship (imports, exports, calls)
    
    Example:
        edge = GraphEdge(
            source_id="main_py_id",
            target_id="utils_py_id",
            type=EdgeType.IMPORTS
        )
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_id: str
    target_id: str
    type: EdgeType = EdgeType.IMPORTS


class Module(BaseModel):
    """
    Represents a logical module/cluster of related files.
    
    Modules are detected based on directory structure and can be
    used to create high-level architecture diagrams.
    
    Attributes:
        id: Unique identifier for the module
        name: Display name (usually directory name like 'auth', 'api')
        file_ids: List of file IDs belonging to this module
        type: Category of module (feature, utility, config, etc.)
    
    Example:
        module = Module(
            name="authentication",
            file_ids=["login_py", "logout_py", "token_py"],
            type=ModuleType.FEATURE
        )
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    file_ids: list[str] = Field(default_factory=list)
    type: ModuleType = ModuleType.FEATURE


class DependencyGraph(BaseModel):
    """
    Complete dependency graph for a repository.
    
    This is the main data structure that contains all information
    about the codebase's dependency structure. It includes:
    - All files as nodes
    - All import relationships as edges
    - Identified entry points (files not imported by others)
    - Detected modules (logical groupings)
    
    Attributes:
        repo_id: Repository this graph belongs to
        nodes: List of all file nodes in the graph
        edges: List of all import relationships
        entry_points: File IDs that are never imported (entry files)
        modules: Detected module clusters
    
    Example:
        graph = DependencyGraph(
            repo_id="my-project",
            nodes=[...],
            edges=[...],
            entry_points=["main_py_id"],
            modules=[...]
        )
    """
    repo_id: str
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    entry_points: list[str] = Field(default_factory=list)
    modules: list[Module] = Field(default_factory=list)


# =============================================================================
# ANALYSIS RESULTS - Output structures for graph analysis
# =============================================================================

class BlastRadiusResult(BaseModel):
    """
    Result of blast radius calculation for a set of files.
    
    Blast radius measures the potential impact of changing a file.
    It answers: "If I modify this file, what else might break?"
    
    This is calculated by finding all files that directly or
    indirectly depend on the target file(s).
    
    Attributes:
        affected_files: List of file IDs that would be affected
        direct_dependents: Count of files directly importing target
        transitive_dependents: Total count including indirect dependents
        depth: Maximum chain length of dependencies
        score: Normalized impact score (1-10, higher = more impact)
    
    Example:
        If modifying utils.py affects auth.py and api.py (which uses auth),
        then transitive_dependents=2 and depth=2.
    """
    affected_files: list[str] = Field(default_factory=list)
    direct_dependents: int = 0
    transitive_dependents: int = 0
    depth: int = 0
    score: int = 1  # 1-10 scale


class Hotspot(BaseModel):
    """
    Represents a highly connected or problematic file.
    
    Hotspots are files that may need refactoring due to:
    - High connectivity (too many imports/importers)
    - Participation in circular dependencies
    - High coupling with other modules
    
    Attributes:
        file_id: Reference to the file
        file_path: Path for display purposes
        score: Hotspot score (higher = more problematic)
        in_degree: Number of files importing this
        out_degree: Number of files this imports
        cycle_participation: Number of cycles this file is part of
    
    The score is calculated as:
        score = in_degree + out_degree + (cycle_participation * 3)
    """
    file_id: str
    file_path: str
    score: float = 0.0
    in_degree: int = 0
    out_degree: int = 0
    cycle_participation: int = 0