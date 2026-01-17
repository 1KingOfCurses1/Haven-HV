"""
Graph Builder
=============

Builds dependency graph from parsed import statements.

This module is responsible for constructing a directed graph representing
the dependency relationships between files in a codebase. It takes the
parsed import statements (from Person 1's parser) and creates:

1. **Nodes**: One for each source file in the repository
2. **Edges**: Import relationships between files
3. **Entry Points**: Files that are never imported (e.g., main.py)
4. **Modules**: Logical groupings based on directory structure

The resulting DependencyGraph can be used for:
- Visualization (via Mermaid diagrams)
- Impact analysis (blast radius)
- Circular dependency detection
- Architecture understanding

Usage:
    from analysis.graph_builder import build
    from models.file import FileNode, Import
    
    graph = build(
        repo_id="my-project",
        files=[file1, file2, ...],
        imports=[import1, import2, ...]
    )

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from collections import defaultdict

from models.file import FileNode, Import
from models.graph import (
    DependencyGraph, GraphNode, GraphEdge, Module,
    NodeType, EdgeType, ModuleType, NodeMetrics
)
from utils.path_utils import resolve_import_path, strip_extension
import uuid


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def build(repo_id: str, files: list[FileNode], imports: list[Import]) -> DependencyGraph:
    """
    Build a complete dependency graph from files and their imports.
    
    This is the main entry point for graph construction. It orchestrates
    the entire graph building process.
    
    Args:
        repo_id: Unique identifier for the repository
        files: List of all FileNode objects from the file scanner
        imports: List of all Import objects from the parser
    
    Returns:
        DependencyGraph: Complete graph with nodes, edges, entry points,
                        and detected modules
    
    Example:
        >>> files = [FileNode(id="f1", path="main.py", ...)]
        >>> imports = [Import(file_id="f1", source="./utils", ...)]
        >>> graph = build("my-repo", files, imports)
        >>> print(f"Built graph with {len(graph.nodes)} nodes")
    """
    # Create lookup maps for efficient resolution
    # file_map: path -> FileNode (for resolving import paths)
    file_map = {f.path: f for f in files}
    # file_id_map: id -> FileNode (for getting file info by ID)
    file_id_map = {f.id: f for f in files}
    
    # Step 1: Create a GraphNode for each file
    nodes = create_nodes(files)
    node_map = {n.file_id: n for n in nodes}
    
    # Step 2: Create edges from import relationships
    # Create global name map for fallback resolution (common in C/C++)
    global_name_map = {f.name: f for f in files}
    edges = create_edges(imports, file_map, file_id_map, global_name_map)
    
    # Step 3: Calculate connectivity metrics for each node
    for node in nodes:
        node.metrics = calculate_metrics(node.file_id, edges)
    
    # Step 4: Find entry points (files with no incoming edges)
    entry_points = find_entry_points(nodes, edges)
    
    # Step 5: Detect logical modules based on directory structure
    modules = detect_modules(nodes, edges, file_id_map)
    
    return DependencyGraph(
        repo_id=repo_id,
        nodes=nodes,
        edges=edges,
        entry_points=entry_points,
        modules=modules
    )


# =============================================================================
# NODE CREATION
# =============================================================================

def create_nodes(files: list[FileNode]) -> list[GraphNode]:
    """
    Create a GraphNode for each source file.
    
    Each file becomes a node in the dependency graph. The node's label
    is the filename (for clean visualization).
    
    Args:
        files: List of FileNode objects from scanning
    
    Returns:
        List of GraphNode objects, one per file
    """
    nodes = []
    for file in files:
        node = GraphNode(
            id=str(uuid.uuid4()),
            file_id=file.id,
            label=file.name,  # Use filename as display label
            type=NodeType.FILE,
            metrics=NodeMetrics()  # Will be calculated later
        )
        nodes.append(node)
    return nodes


# =============================================================================
# EDGE CREATION
# =============================================================================

def create_edges(
    imports: list[Import], 
    file_map: dict[str, FileNode],
    file_id_map: dict[str, FileNode],
    global_name_map: Optional[dict[str, FileNode]] = None
) -> list[GraphEdge]:
    """
    Create edges from import statements.
    
    For each import, we:
    1. Get the file containing the import (source)
    2. Resolve the import path to find the target file
    3. Create an edge from source to target
    
    External imports (from node_modules, pip packages) are skipped
    as they're not part of the codebase.
    
    Args:
        imports: List of Import objects from parsing
        file_map: Mapping of file paths to FileNode objects
        file_id_map: Mapping of file IDs to FileNode objects
    
    Returns:
        List of GraphEdge objects representing import relationships
    """
    edges = []
    
    for imp in imports:
        # Get the file that contains this import statement
        source_file = file_id_map.get(imp.file_id)
        if not source_file:
            continue  # Source file not found, skip
        
        # Resolve the import path to an absolute path
        resolved_path = resolve_import_path(imp.source, source_file.path)
        
        # Try to find the target file with various possible extensions
        target_file = _resolve_target_file(resolved_path, file_map)
        
        # FALLBACK: If not found and it's C/C++, try global name search
        # This handles cases like #include <header.h> when we don't know include paths
        if not target_file and global_name_map:
            # Try exact name match from import source
            import_name = imp.source.split("/")[-1]
            if import_name in global_name_map:
                target_file = global_name_map[import_name]
        
        # Create edge if we found the target and it's not self-import
        if target_file and target_file.id != imp.file_id:
            edge = GraphEdge(
                id=str(uuid.uuid4()),
                source_id=imp.file_id,    # Who is importing
                target_id=target_file.id,  # What is being imported
                type=EdgeType.IMPORTS
            )
            edges.append(edge)
    
    return edges


def _resolve_target_file(
    resolved_path: str, 
    file_map: dict[str, FileNode]
) -> Optional[FileNode]:
    """
    Try to find a file matching the resolved import path.
    
    Import paths often don't include file extensions, so we try
    multiple possibilities:
    - Exact path (if extension included)
    - Path + common extensions (.py, .ts, .tsx, .js, .jsx)
    - Path as directory + index file
    - Path as directory + __init__.py (Python packages)
    
    Args:
        resolved_path: The resolved absolute import path
        file_map: Mapping of file paths to FileNode objects
    
    Returns:
        FileNode if found, None otherwise
    """
    # All possible paths to try, in order of likelihood
    possible_paths = [
        resolved_path,                    # Exact match
        resolved_path + ".py",            # Python
        resolved_path + ".ts",            # TypeScript
        resolved_path + ".tsx",           # TypeScript React
        resolved_path + ".js",            # JavaScript
        resolved_path + ".jsx",           # JavaScript React
        resolved_path + ".h",             # C/C++ header
        resolved_path + ".c",             # C source
        resolved_path + ".hpp",           # C++ header
        resolved_path + ".cpp",           # C++ source
        resolved_path + "/index.py",      # Python package index
        resolved_path + "/index.ts",      # TypeScript barrel
        resolved_path + "/index.js",      # JavaScript barrel
        resolved_path + "/__init__.py",   # Python package init
    ]
    
    for path in possible_paths:
        if path in file_map:
            return file_map[path]
    
    return None


# =============================================================================
# ENTRY POINT DETECTION
# =============================================================================

def find_entry_points(nodes: list[GraphNode], edges: list[GraphEdge]) -> list[str]:
    """
    Find files that are never imported by other files.
    
    Entry points are files with no incoming edges in the dependency graph.
    These are typically:
    - main.py / index.ts (application entry)
    - CLI scripts
    - Test files
    - Configuration files
    
    Args:
        nodes: List of all graph nodes
        edges: List of all import edges
    
    Returns:
        List of file IDs for files that are never imported
    
    Example:
        If main.py imports utils.py and auth.py, but nothing imports main.py,
        then main.py is an entry point.
    """
    # Collect all file IDs that are targets of imports
    imported_ids = {edge.target_id for edge in edges}
    
    # Entry points are files that are never imported
    entry_points = []
    for node in nodes:
        if node.file_id not in imported_ids:
            entry_points.append(node.file_id)
    
    return entry_points


# =============================================================================
# MODULE DETECTION
# =============================================================================

def detect_modules(
    nodes: list[GraphNode], 
    edges: list[GraphEdge],
    file_id_map: dict[str, FileNode]
) -> list[Module]:
    """
    Cluster files into logical modules based on directory structure.
    
    Modules represent high-level architectural components. We detect
    them by grouping files by their top-level directory and inferring
    the module type from conventional directory names.
    
    Args:
        nodes: List of all graph nodes
        edges: List of all edges (for future: could use import patterns)
        file_id_map: Mapping of file IDs to FileNode objects
    
    Returns:
        List of Module objects representing file clusters
    
    Example:
        Files in 'src/auth/' become an 'auth' module of type FEATURE
        Files in 'src/utils/' become a 'utils' module of type UTILITY
    """
    # Group files by their top-level directory
    dir_groups: dict[str, list[str]] = defaultdict(list)
    
    for node in nodes:
        file = file_id_map.get(node.file_id)
        if not file:
            continue
        
        # Parse the path to get the top-level directory
        path_parts = file.path.split("/")
        if len(path_parts) > 1:
            top_dir = path_parts[0]  # First directory in path
        else:
            top_dir = "root"  # Files in repository root
        
        dir_groups[top_dir].append(node.file_id)
    
    # Create Module objects from directory groups
    modules = []
    for dir_name, file_ids in dir_groups.items():
        if not file_ids:
            continue
        
        # Infer module type from directory name
        module_type = _infer_module_type(dir_name)
        
        module = Module(
            id=str(uuid.uuid4()),
            name=dir_name,
            file_ids=file_ids,
            type=module_type
        )
        modules.append(module)
    
    return modules


def _infer_module_type(dir_name: str) -> ModuleType:
    """
    Infer the module type from a directory name.
    
    Uses common naming conventions to categorize directories:
    - test, tests, __tests__, spec -> TEST
    - api, routes, handlers -> API
    - utils, helpers, lib, common -> UTILITY
    - config, settings, constants -> CONFIG
    - Everything else -> FEATURE
    
    Args:
        dir_name: Name of the directory
    
    Returns:
        ModuleType enum value
    """
    name_lower = dir_name.lower()
    
    # Test directories
    if name_lower in ("test", "tests", "__tests__", "spec", "specs"):
        return ModuleType.TEST
    
    # API/routing directories
    elif name_lower in ("api", "routes", "endpoints", "handlers", "controllers"):
        return ModuleType.API
    
    # Utility directories
    elif name_lower in ("utils", "util", "utilities", "helpers", "lib", "common", "shared"):
        return ModuleType.UTILITY
    
    # Configuration directories
    elif name_lower in ("config", "configs", "configuration", "settings", "constants"):
        return ModuleType.CONFIG
    
    # Default to feature module
    else:
        return ModuleType.FEATURE


# =============================================================================
# METRICS CALCULATION
# =============================================================================

def calculate_metrics(node_id: str, edges: list[GraphEdge]) -> NodeMetrics:
    """
    Calculate connectivity metrics for a node.
    
    Metrics calculated:
    - in_degree: Number of files that import this node
    - out_degree: Number of files this node imports
    
    These metrics help identify:
    - Core utilities (high in_degree)
    - God files (high out_degree)
    - Isolated files (low both)
    
    Args:
        node_id: The file ID to calculate metrics for
        edges: List of all graph edges
    
    Returns:
        NodeMetrics with in_degree and out_degree
    
    Example:
        If utils.py is imported by 5 files and imports 2 files:
        NodeMetrics(in_degree=5, out_degree=2)
    """
    # Count incoming edges (files that import this node)
    in_degree = sum(1 for e in edges if e.target_id == node_id)
    
    # Count outgoing edges (files this node imports)
    out_degree = sum(1 for e in edges if e.source_id == node_id)
    
    return NodeMetrics(
        in_degree=in_degree,
        out_degree=out_degree
    )