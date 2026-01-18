"""
Code Parser
===========

Parses source code files and extracts structural information.

This module is responsible for parsing source code files and extracting:
- Functions and async functions
- Classes and their methods
- Import statements (both relative and absolute)
- Function signatures, parameters, and return types
- Docstrings and documentation

Supported Languages:
    - Python: Uses Python's built-in ast module for accurate parsing
    - JavaScript/TypeScript: Uses regex-based extraction (simplified)
    - C/C++: Uses regex-based extraction

Key Functions:
    parse_file(file_node): Main entry point - routes to appropriate parser
    parse_python(file_node): Parses Python files using AST
    parse_javascript(file_node): Parses JS/TS files using regex
    parse_c(file_node): Parses C/CPP files using regex

Usage:
    from ingestion.parser import parse_file
    from models.file import FileNode
    
    file = FileNode(id="f1", path="main.py", content="...", language="python")
    result = await parse_file(file)
    
    for entity in result.entities:
        print(f"{entity.type}: {entity.name}")
    
    for imp in result.imports:
        print(f"Import: {imp.source}")

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import ast
import re
from typing import Optional
import uuid

from models.file import (
    FileNode, CodeEntity, Import, ParseResult, ParseError,
    EntityType, Parameter
)
from utils.path_utils import is_relative_import, is_external_import, resolve_import_path


async def parse_file(file_node: FileNode) -> ParseResult:
    """
    Main entry point. Routes to appropriate parser based on language.
    Returns ParseResult with entities and imports.
    """
    result = ParseResult(file_id=file_node.id)

    if file_node.language == "python":
        return await parse_python(file_node)
    elif file_node.language in ("typescript", "javascript"):
        return await parse_javascript(file_node)
    elif file_node.language in ("c", "cpp"):
        return await parse_c(file_node)
    else:
        # For unsupported languages, return empty result
        return result


async def parse_python(file_node: FileNode) -> ParseResult:
    """
    Parses Python using ast module.
    Extracts functions, classes, imports.
    """
    result = ParseResult(file_id=file_node.id)

    try:
        tree = ast.parse(file_node.content)
    except SyntaxError as e:
        result.errors.append(ParseError(
            line=e.lineno or 0,
            column=e.offset or 0,
            message=str(e.msg)
        ))
        return result

    # Extract entities and imports
    for node in ast.walk(tree):
        # Functions
        if isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
            entity = _parse_python_function(node, file_node.id)
            result.entities.append(entity)

        # Classes
        elif isinstance(node, ast.ClassDef):
            entity = _parse_python_class(node, file_node.id)
            result.entities.append(entity)

            # Also extract methods as separate entities
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    method = _parse_python_function(item, file_node.id)
                    method.type = EntityType.METHOD
                    result.entities.append(method)

        # Imports
        elif isinstance(node, ast.Import):
            for alias in node.names:
                imp = Import(
                    id=str(uuid.uuid4()),
                    file_id=file_node.id,
                    source=alias.name,
                    is_relative=False,
                    is_external=True,  # Standard imports are external
                    imported_names=[alias.asname or alias.name],
                    line=node.lineno
                )
                result.imports.append(imp)

        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            level = node.level

            # Determine if relative import
            is_rel = level > 0

            imp = Import(
                id=str(uuid.uuid4()),
                file_id=file_node.id,
                source=("." * level) + module if is_rel else module,
                is_relative=is_rel,
                is_external=not is_rel,
                imported_names=[alias.name for alias in node.names],
                line=node.lineno
            )
            result.imports.append(imp)

    return result


def _parse_python_function(node: ast.FunctionDef | ast.AsyncFunctionDef, file_id: str) -> CodeEntity:
    """Parse a Python function/method into CodeEntity."""
    # Build signature
    is_async = isinstance(node, ast.AsyncFunctionDef)
    prefix = "async def" if is_async else "def"

    # Get parameters
    params = []
    for arg in node.args.args:
        param = Parameter(
            name=arg.arg,
            type=ast.unparse(arg.annotation) if arg.annotation else None,
            is_optional=False
        )
        params.append(param)

    # Handle defaults (work backwards)
    num_defaults = len(node.args.defaults)
    if num_defaults > 0:
        for i in range(num_defaults):
            idx = len(params) - num_defaults + i
            if idx >= 0:
                params[idx].is_optional = True
                params[idx].default_value = ast.unparse(node.args.defaults[i])

    # Build signature string
    param_str = ", ".join(
        f"{p.name}: {p.type}" if p.type else p.name
        for p in params
    )
    return_type = ast.unparse(node.returns) if node.returns else None
    signature = f"{prefix} {node.name}({param_str})"
    if return_type:
        signature += f" -> {return_type}"

    # Get docstring
    docstring = ast.get_docstring(node)

    return CodeEntity(
        id=str(uuid.uuid4()),
        file_id=file_id,
        name=node.name,
        type=EntityType.FUNCTION,
        start_line=node.lineno,
        end_line=node.end_lineno or node.lineno,
        signature=signature,
        docstring=docstring,
        exported=not node.name.startswith("_"),
        parameters=params,
        return_type=return_type
    )


def _parse_python_class(node: ast.ClassDef, file_id: str) -> CodeEntity:
    """Parse a Python class into CodeEntity."""
    # Build signature with bases
    bases = [ast.unparse(b) for b in node.bases]
    base_str = f"({', '.join(bases)})" if bases else ""
    signature = f"class {node.name}{base_str}"

    # Get docstring
    docstring = ast.get_docstring(node)

    return CodeEntity(
        id=str(uuid.uuid4()),
        file_id=file_id,
        name=node.name,
        type=EntityType.CLASS,
        start_line=node.lineno,
        end_line=node.end_lineno or node.lineno,
        signature=signature,
        docstring=docstring,
        exported=not node.name.startswith("_"),
        parameters=[],
        return_type=None
    )


async def parse_javascript(file_node: FileNode) -> ParseResult:
    """
    Parses JavaScript/TypeScript using regex-based extraction.
    This is a simplified parser - for production, use tree-sitter.
    """
    result = ParseResult(file_id=file_node.id)
    content = file_node.content
    lines = content.split("\n")

    # Regex patterns for JS/TS
    function_pattern = re.compile(
        r'^(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)',
        re.MULTILINE
    )

    arrow_pattern = re.compile(
        r'^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\([^)]*\)\s*=>',
        re.MULTILINE
    )

    class_pattern = re.compile(
        r'^(?:export\s+)?class\s+(\w+)(?:\s+extends\s+(\w+))?',
        re.MULTILINE
    )

    import_pattern = re.compile(
        r'^import\s+(?:{([^}]+)}|(\w+))\s+from\s+[\'"]([^\'"]+)[\'"]',
        re.MULTILINE
    )

    # Find functions
    try:
        for match in function_pattern.finditer(content):
            name = match.group(1)
            params_str = match.group(2)
            line = content[:match.start()].count("\n") + 1

            # Find end of function (simplified - count braces)
            end_line = _find_block_end(lines, line - 1)

            params = _parse_js_params(params_str)

            entity = CodeEntity(
                id=str(uuid.uuid4()),
                file_id=file_node.id,
                name=name,
                type=EntityType.FUNCTION,
                start_line=line,
                end_line=end_line,
                signature=f"function {name}({params_str})",
                exported="export" in match.group(0),
                parameters=params
            )
            result.entities.append(entity)
    except Exception as e:
        result.errors.append(ParseError(
            line=0,
            column=0,
            message=f"Error parsing functions: {e}"
        ))

    # Find arrow functions
    for match in arrow_pattern.finditer(content):
        name = match.group(1)
        line = content[:match.start()].count("\n") + 1
        end_line = _find_block_end(lines, line - 1)

        entity = CodeEntity(
            id=str(uuid.uuid4()),
            file_id=file_node.id,
            name=name,
            type=EntityType.FUNCTION,
            start_line=line,
            end_line=end_line,
            signature=f"const {name} = () =>",
            exported="export" in match.group(0),
            parameters=[]
        )
        result.entities.append(entity)

    # Find classes
    for match in class_pattern.finditer(content):
        name = match.group(1)
        extends = match.group(2)
        line = content[:match.start()].count("\n") + 1
        end_line = _find_block_end(lines, line - 1)

        signature = f"class {name}"
        if extends:
            signature += f" extends {extends}"

        entity = CodeEntity(
            id=str(uuid.uuid4()),
            file_id=file_node.id,
            name=name,
            type=EntityType.CLASS,
            start_line=line,
            end_line=end_line,
            signature=signature,
            exported="export" in match.group(0),
            parameters=[]
        )
        result.entities.append(entity)

    # Find imports
    for match in import_pattern.finditer(content):
        names_braces = match.group(1)
        default_name = match.group(2)
        source = match.group(3)
        line = content[:match.start()].count("\n") + 1

        if names_braces:
            imported = [n.strip() for n in names_braces.split(",")]
        elif default_name:
            imported = [default_name]
        else:
            imported = []

        imp = Import(
            id=str(uuid.uuid4()),
            file_id=file_node.id,
            source=source,
            is_relative=is_relative_import(source),
            is_external=is_external_import(source),
            imported_names=imported,
            line=line
        )
        result.imports.append(imp)

    return result


async def parse_c(file_node: FileNode) -> ParseResult:
    """
    Parses C/C++ using regex-based extraction.
    Extracts #include as imports and function definitions.
    """
    result = ParseResult(file_id=file_node.id)
    content = file_node.content
    lines = content.split("\n")

    # Regex patterns for C/C++
    function_pattern = re.compile(
        r'^[\w\*\s]+?\s+(\w+)\s*\(([^)]*)\)\s*(?:const\s*)?{',
        re.MULTILINE
    )

    class_pattern = re.compile(
        r'^class\s+(\w+)(?:\s+:\s*[\w\*\s,<>]+)?\s*{',
        re.MULTILINE
    )

    include_pattern = re.compile(
        r'^#include\s+["<]([^">]+)[">]',
        re.MULTILINE
    )

    # Find functions
    for match in function_pattern.finditer(content):
        name = match.group(1)
        params_str = match.group(2)
        
        if name in ("if", "while", "for", "switch", "return"):
            continue
            
        line = content[:match.start()].count("\n") + 1
        end_line = _find_block_end(lines, line - 1)

        entity = CodeEntity(
            id=str(uuid.uuid4()),
            file_id=file_node.id,
            name=name,
            type=EntityType.FUNCTION,
            start_line=line,
            end_line=end_line,
            signature=f"{name}({params_str})",
            exported=not file_node.path.endswith(".c")
        )
        result.entities.append(entity)

    # Find classes
    for match in class_pattern.finditer(content):
        name = match.group(1)
        line = content[:match.start()].count("\n") + 1
        end_line = _find_block_end(lines, line - 1)

        entity = CodeEntity(
            id=str(uuid.uuid4()),
            file_id=file_node.id,
            name=name,
            type=EntityType.CLASS,
            start_line=line,
            end_line=end_line,
            signature=f"class {name}",
            exported=True
        )
        result.entities.append(entity)

    # Find includes
    for match in include_pattern.finditer(content):
        source = match.group(1)
        line = content[:match.start()].count("\n") + 1

        imp = Import(
            id=str(uuid.uuid4()),
            file_id=file_node.id,
            source=source,
            is_relative='"' in match.group(0),
            is_external='<' in match.group(0),
            imported_names=[],
            line=line
        )
        result.imports.append(imp)

    return result


def _find_block_end(lines: list[str], start_idx: int) -> int:
    """Find the end line of a code block by counting braces."""
    try:
        brace_count = 0
        started = False

        for i in range(start_idx, min(start_idx + 500, len(lines))):
            line = lines[i]
            for char in line:
                if char == "{":
                    brace_count += 1
                    started = True
                elif char == "}":
                    brace_count -= 1

            if started and brace_count == 0:
                return i + 1
                
        return min(start_idx + 1, len(lines))
    except Exception:
        return start_idx + 1


def _parse_js_params(params_str: str) -> list[Parameter]:
    """Parse JavaScript parameter string into Parameter list."""
    if not params_str.strip():
        return []

    params = []
    for p in params_str.split(","):
        p = p.strip()
        if not p:
            continue

        if ":" in p:
            name, type_str = p.split(":", 1)
            param = Parameter(
                name=name.strip(),
                type=type_str.strip(),
                is_optional="?" in name
            )
        else:
            param = Parameter(
                name=p.replace("?", "").strip(),
                is_optional="?" in p
            )
        params.append(param)

    return params