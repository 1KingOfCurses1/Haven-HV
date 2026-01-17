"""
Mermaid Diagram Generator
=========================

Converts dependency graph to Mermaid diagram syntax for visualization.

This module transforms the internal DependencyGraph data structure into
Mermaid.js diagram syntax, which can be rendered as interactive SVG
diagrams in documentation, web interfaces, or markdown files.

DIAGRAM TYPES:
--------------
1. Simple Diagram (generate_simple):
   - Basic flowchart showing all files and their dependencies
   - Best for small repositories (< 20 files)
   - No grouping or styling

2. Grouped Diagram (_generate_grouped_diagram):
   - Files organized into subgraphs by module/folder
   - Entry points highlighted with stadium-shaped nodes
   - Optional file highlighting for focus areas

3. Module Diagram (generate_module_diagram):
   - High-level view showing only modules (not individual files)
   - Best for large repositories (> 50 files)
   - Shows inter-module dependencies

MERMAID SYNTAX REFERENCE:
-------------------------
- graph TD: Top-down flowchart
- graph LR: Left-right flowchart
- A[Label]: Rectangle node
- A([Label]): Stadium-shaped node (entry points)
- A --> B: Arrow from A to B
- subgraph name[Label]: Group nodes together

NODE ID SANITIZATION:
---------------------
Mermaid has strict rules for node IDs:
- Must start with a letter
- Can only contain alphanumeric and underscores
- The _sanitize_id() function handles this conversion

FUNCTIONS:
----------
- generate(): Main entry point, auto-selects diagram type
- generate_simple(): Basic diagram without grouping
- generate_module_diagram(): High-level module view
- _generate_grouped_diagram(): Diagram with subgraphs
- _node_to_mermaid(): Convert single node to syntax
- _edge_to_mermaid(): Convert single edge to syntax
- _sanitize_id(): Clean file path for valid Mermaid ID

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

import re
from typing import Optional
from pydantic import BaseModel, Field

from models.graph import DependencyGraph, GraphNode, GraphEdge, Module


class DiagramOptions(BaseModel):
    """Options for diagram generation."""
    direction: str = "TD"  # TD, LR, BT, RL
    max_nodes: int = 50  # Cluster if more
    highlight_files: list[str] = Field(default_factory=list)
    show_external: bool = False
    group_by_module: bool = True
    color_scheme: str = "default"  # default, monochrome, by_type


def generate(
    graph: DependencyGraph, 
    options: Optional[DiagramOptions] = None
) -> str:
    """
    Main entry point. Returns complete Mermaid diagram string.
    """
    if options is None:
        options = DiagramOptions()
    
    # If graph is too large, use module-level diagram
    if len(graph.nodes) > options.max_nodes and graph.modules:
        return generate_module_diagram(graph.modules, graph)
    
    if options.group_by_module and graph.modules:
        return _generate_grouped_diagram(graph, options)
    else:
        return generate_simple(graph)


def generate_simple(graph: DependencyGraph) -> str:
    """
    Generates a simple diagram without subgraphs or styling.
    Good for small repos.
    """
    lines = [f"graph TD"]
    
    # Add nodes
    for node in graph.nodes:
        node_str = _node_to_mermaid(node, node.file_id in graph.entry_points)
        lines.append(f"    {node_str}")
    
    # Add edges
    for edge in graph.edges:
        edge_str = _edge_to_mermaid(edge, graph)
        if edge_str:
            lines.append(f"    {edge_str}")
    
    return "\n".join(lines)


def _generate_grouped_diagram(
    graph: DependencyGraph, 
    options: DiagramOptions
) -> str:
    """
    Generates diagram with files grouped into subgraphs by module.
    """
    lines = [f"graph {options.direction}"]
    
    # Create file_id to node mapping
    node_map = {n.file_id: n for n in graph.nodes}
    
    # Track which files are in modules
    files_in_modules = set()
    
    # Add subgraphs for each module
    for module in graph.modules:
        if not module.file_ids:
            continue
        
        subgraph_id = _sanitize_id(module.name)
        subgraph_label = module.name.replace("_", " ").title()
        
        lines.append(f"    subgraph {subgraph_id}[{subgraph_label}]")
        
        for file_id in module.file_ids:
            if file_id in node_map:
                node = node_map[file_id]
                node_str = _node_to_mermaid(node, file_id in graph.entry_points)
                lines.append(f"        {node_str}")
                files_in_modules.add(file_id)
        
        lines.append("    end")
    
    # Add any files not in modules
    orphan_files = [n for n in graph.nodes if n.file_id not in files_in_modules]
    if orphan_files:
        for node in orphan_files:
            node_str = _node_to_mermaid(node, node.file_id in graph.entry_points)
            lines.append(f"    {node_str}")
    
    # Add edges
    for edge in graph.edges:
        edge_str = _edge_to_mermaid(edge, graph)
        if edge_str:
            lines.append(f"    {edge_str}")
    
    # Add highlighting styles
    if options.highlight_files:
        lines.append("")
        for file_id in options.highlight_files:
            if file_id in node_map:
                safe_id = _sanitize_id(file_id)
                lines.append(f"    style {safe_id} fill:#f9f,stroke:#333,stroke-width:2px")
    
    return "\n".join(lines)


def generate_module_diagram(
    modules: list[Module], 
    graph: DependencyGraph
) -> str:
    """
    Generates high-level diagram showing only modules and their relationships.
    Good for large repos.
    """
    lines = ["graph TD"]
    
    # Create module nodes
    for module in modules:
        safe_id = _sanitize_id(module.name)
        file_count = len(module.file_ids)
        label = f"{module.name} ({file_count} files)"
        lines.append(f"    {safe_id}[{label}]")
    
    # Find inter-module relationships
    # Build file_id to module mapping
    file_to_module: dict[str, str] = {}
    for module in modules:
        for file_id in module.file_ids:
            file_to_module[file_id] = module.name
    
    # Track module connections (avoid duplicates)
    module_edges: set[tuple[str, str]] = set()
    
    for edge in graph.edges:
        source_module = file_to_module.get(edge.source_id)
        target_module = file_to_module.get(edge.target_id)
        
        if source_module and target_module and source_module != target_module:
            module_edges.add((source_module, target_module))
    
    # Add module-level edges
    for source, target in module_edges:
        source_id = _sanitize_id(source)
        target_id = _sanitize_id(target)
        lines.append(f"    {source_id} --> {target_id}")
    
    return "\n".join(lines)


def _node_to_mermaid(node: GraphNode, is_entry_point: bool = False) -> str:
    """
    Converts a single node to Mermaid syntax.
    Entry points get rounded rectangles, others get square brackets.
    """
    safe_id = _sanitize_id(node.file_id)
    # Quote labels to handle special characters safely
    label = f'"{node.label}"'
    
    if is_entry_point:
        # Stadium-shaped node for entry points
        return f"{safe_id}([{label}])"
    else:
        # Default rectangle
        return f"{safe_id}[{label}]"


def _edge_to_mermaid(edge: GraphEdge, graph: DependencyGraph) -> str:
    """
    Converts an edge to Mermaid syntax.
    """
    source_id = _sanitize_id(edge.source_id)
    target_id = _sanitize_id(edge.target_id)
    
    return f"{source_id} --> {target_id}"


def _sanitize_id(file_path: str) -> str:
    """
    Converts file path to valid Mermaid node ID.
    Replaces special characters with underscores.
    """
    # Remove extension
    if "." in file_path:
        file_path = file_path.rsplit(".", 1)[0]
    
    # Replace special characters
    sanitized = re.sub(r'[^a-zA-Z0-9]', '_', file_path)
    
    # Remove consecutive underscores
    while "__" in sanitized:
        sanitized = sanitized.replace("__", "_")
    
    # Remove leading/trailing underscores
    sanitized = sanitized.strip("_")
    
    # Ensure it starts with a letter
    if sanitized and not sanitized[0].isalpha():
        sanitized = "f_" + sanitized
    
    return sanitized or "node"