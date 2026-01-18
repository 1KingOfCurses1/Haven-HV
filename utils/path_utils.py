"""
Path Utilities
==============

Helper functions for path resolution and manipulation.

This module provides utility functions for working with file paths,
particularly for resolving import statements to actual file locations.
It handles:

- Resolving relative imports to absolute paths
- Detecting relative vs external imports
- Normalizing path separators across platforms
- Extracting file extensions
- Computing relative paths

Key Functions:
    resolve_import_path(import_source, current_file, aliases): 
        Resolves relative/aliased imports to absolute paths
    is_relative_import(path): Checks if import starts with . or ..
    is_external_import(path, aliases): Checks if import is from packages
    normalize_path(path): Converts to forward slashes, removes redundancy
    get_extension(path): Returns file extension including dot
    strip_extension(path): Returns path without extension
    get_relative_path(file_path, base_path): Computes relative path

Usage:
    from utils.path_utils import resolve_import_path, is_relative_import
    
    # Resolve relative import
    resolved = resolve_import_path("./utils", "src/auth/login.ts")
    # Returns: "src/auth/utils"
    
    # Check import type
    is_relative_import("./utils")  # True
    is_relative_import("lodash")   # False

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import os
import posixpath
from typing import Optional


def resolve_import_path(
    import_source: str,
    current_file: str,
    aliases: Optional[dict[str, str]] = None
) -> str:
    """
    Resolves relative import to absolute path.

    Args:
        import_source: The import string (e.g., './utils', '@/lib/auth')
        current_file: Path of file containing the import
        aliases: Path aliases (e.g., {'@': 'src'})

    Returns:
        Resolved absolute path relative to repo root

    Examples:
        resolve_import_path('./utils', 'src/auth/login.ts')
        # Returns: 'src/auth/utils'

        resolve_import_path('../shared', 'src/auth/login.ts')
        # Returns: 'src/shared'

        resolve_import_path('@/lib/db', 'src/auth/login.ts', {'@': 'src'})
        # Returns: 'src/lib/db'
    """
    # Normalize path separators
    current_file = normalize_path(current_file)

    # Handle aliased imports
    if aliases:
        for alias, replacement in aliases.items():
            if import_source.startswith(alias + "/"):
                import_source = import_source.replace(alias, replacement, 1)
                return normalize_path(import_source)

    # Handle relative imports
    if is_relative_import(import_source):
        current_dir = posixpath.dirname(current_file)
        resolved = posixpath.normpath(posixpath.join(current_dir, import_source))
        return normalize_path(resolved)

    # External import - return as-is
    return import_source


def is_relative_import(path: str) -> bool:
    """
    Returns True if import path is relative.
    In JS/Python this usually starts with . or ..
    In C/C++ it can be just the filename if it's in the same dir.
    """
    if path.startswith("./") or path.startswith("../") or path == ".":
        return True
    
    # If it's a simple filename with extension and no leading slash, 
    # and not obviously a package name, treat as potentially relative
    if "/" not in path and "." in path and not path.startswith("/"):
        return True
        
    return False


def is_external_import(path: str, aliases: Optional[dict[str, str]] = None) -> bool:
    """
    Returns True if import is from node_modules (not relative, not aliased).
    """
    if is_relative_import(path):
        return False

    # Check if it matches any alias
    if aliases:
        for alias in aliases:
            if path.startswith(alias + "/") or path == alias:
                return False

    # If not relative and not aliased, it's external
    return True


def normalize_path(path: str) -> str:
    """
    Normalizes path separators and removes redundant parts.
    Always uses forward slashes.
    """
    # Convert backslashes to forward slashes
    path = path.replace("\\", "/")
    # Remove redundant separators
    while "//" in path:
        path = path.replace("//", "/")
    # Remove trailing slash
    if path.endswith("/") and len(path) > 1:
        path = path[:-1]
    return path


def get_extension(path: str) -> str:
    """
    Returns file extension including the dot.

    Examples:
        get_extension('main.py') -> '.py'
        get_extension('script.test.ts') -> '.ts'
        get_extension('Makefile') -> ''
    """
    _, ext = os.path.splitext(path)
    return ext


def strip_extension(path: str) -> str:
    """
    Returns path without extension.

    Examples:
        strip_extension('main.py') -> 'main'
        strip_extension('src/utils.ts') -> 'src/utils'
    """
    root, _ = os.path.splitext(path)
    return root


def get_relative_path(file_path: str, base_path: str) -> str:
    """
    Gets the relative path from base_path to file_path.
    """
    file_path = normalize_path(os.path.abspath(file_path))
    base_path = normalize_path(os.path.abspath(base_path))

    if file_path.startswith(base_path):
        rel = file_path[len(base_path):]
        if rel.startswith("/"):
            rel = rel[1:]
        return rel
    return file_path