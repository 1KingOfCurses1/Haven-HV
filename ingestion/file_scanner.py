"""
File Scanner
============

Scans cloned repository directories and extracts file information.

This module is responsible for traversing a cloned repository's directory
structure, identifying source code files, and creating FileNode objects
for each file. It handles:

- Language detection based on file extension
- Ignoring binary files, build artifacts, and dependency directories
- Reading file contents with proper encoding handling
- Calculating file hashes for change detection
- Generating language statistics for repositories

Key Functions:
    scan(repo_path, repo_id): Main entry point - scans entire repository
    should_ignore(path, name): Determines if a file/directory should be skipped
    detect_language(file_path): Detects programming language from extension
    get_language_stats(files): Calculates language distribution statistics

Usage:
    from ingestion.file_scanner import scan
    
    files = await scan("/path/to/repo", "repo-123")
    for file in files:
        print(f"{file.path}: {file.language}")

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import asyncio
import hashlib
import os
from pathlib import Path
from typing import Optional
import aiofiles

from core.config import config
from models.file import FileNode
from utils.path_utils import normalize_path, get_extension
import uuid


# Language detection by extension
EXTENSION_TO_LANGUAGE = {
    ".py": "python",
    ".pyw": "python",
    ".pyi": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".scala": "scala",
    ".vue": "vue",
    ".svelte": "svelte",
    ".md": "markdown",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".xml": "xml",
    ".html": "html",
    ".css": "css",
    ".scss": "scss",
    ".sass": "sass",
    ".less": "less",
    ".sql": "sql",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
    ".ps1": "powershell",
}

# Default ignore patterns
DEFAULT_IGNORE_DIRS = {
    ".git", ".svn", ".hg",
    "node_modules", "vendor", "venv", ".venv", "__pycache__",
    ".env", ".env.local",
    "dist", "build", "out", "target",
    ".next", ".nuxt", ".output",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "coverage", ".coverage",
    ".idea", ".vscode",
    "eggs", "*.egg-info",
}

DEFAULT_IGNORE_FILES = {
    ".env", ".env.local", ".env.production",
    ".DS_Store", "Thumbs.db",
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Pipfile.lock",
}

IGNORE_EXTENSIONS = {
    ".pyc", ".pyo", ".class", ".o", ".obj",
    ".log", ".lock",
    ".exe", ".dll", ".so", ".dylib",
    ".zip", ".tar", ".gz", ".rar", ".7z",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp",
    ".mp3", ".mp4", ".wav", ".avi", ".mov",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx",
    ".woff", ".woff2", ".ttf", ".eot",
}


def should_ignore(path: str, name: str) -> bool:
    """
    Returns True if path should be ignored based on ignore patterns.
    """
    # Check directory patterns
    if name in DEFAULT_IGNORE_DIRS:
        return True

    # Check file patterns
    if name in DEFAULT_IGNORE_FILES:
        return True

    # Check extensions
    ext = get_extension(name).lower()
    if ext in IGNORE_EXTENSIONS:
        return True

    # Check config patterns
    for pattern in config.analysis.ignore_patterns:
        if pattern in path:
            return True

    return False


def detect_language(file_path: str) -> str:
    """
    Detects programming language from file extension.
    Returns 'unknown' if not recognized.
    """
    ext = get_extension(file_path).lower()
    return EXTENSION_TO_LANGUAGE.get(ext, "unknown")


def calculate_hash(content: str) -> str:
    """
    Returns SHA256 hash of content for caching/change detection.
    """
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


async def read_file(file_path: str) -> Optional[str]:
    """
    Reads and returns file contents as string.
    Handles encoding issues gracefully.
    Returns None if file can't be read.
    """
    try:
        async with aiofiles.open(file_path, mode='r', encoding='utf-8') as f:
            return await f.read()
    except UnicodeDecodeError:
        try:
            async with aiofiles.open(file_path, mode='r', encoding='latin-1') as f:
                return await f.read()
        except Exception:
            return None
    except Exception:
        return None


async def scan(repo_path: str, repo_id: str) -> list[FileNode]:
    """
    Scans entire repository and returns list of FileNode objects.
    Skips ignored directories and binary files.

    Args:
        repo_path: Absolute path to the cloned repository
        repo_id: ID of the repository in the database

    Returns:
        List of FileNode objects representing all scannable files
    """
    files: list[FileNode] = []
    repo_path = os.path.abspath(repo_path)
    max_file_size = config.analysis.max_file_size_kb * 1024

    for root, dirs, filenames in os.walk(repo_path):
        # Filter out ignored directories (modify in-place to skip traversal)
        dirs[:] = [d for d in dirs if not should_ignore(root, d)]

        for filename in filenames:
            # Skip ignored files
            if should_ignore(root, filename):
                continue

            file_path = os.path.join(root, filename)
            rel_path = os.path.relpath(file_path, repo_path)
            rel_path = normalize_path(rel_path)

            # Skip files that are too large
            try:
                file_size = os.path.getsize(file_path)
                if file_size > max_file_size:
                    continue
            except OSError:
                continue

            # Detect language
            language = detect_language(filename)

            # Only process known languages (skip binaries and unknown files)
            if language == "unknown":
                # Still include config files and documentation
                ext = get_extension(filename).lower()
                allowed_docs = {".json", ".yaml", ".yml", ".toml", ".md", ".txt", ".rst", ".sh", ""}
                
                # Check for standard extensionless files
                standard_files = {"README", "LICENSE", "INSTALL", "CONTRIBUTING", "Dockerfile"}
                
                if ext not in allowed_docs and filename not in standard_files:
                    continue

            # Read file content
            content = await read_file(file_path)
            if content is None:
                continue

            # Create FileNode
            file_node = FileNode(
                id=str(uuid.uuid4()),
                repo_id=repo_id,
                path=rel_path,
                name=filename,
                extension=get_extension(filename),
                language=language,
                content=content,
                line_count=content.count("\n") + 1,
                hash=calculate_hash(content)
            )
            files.append(file_node)

    return files


async def get_language_stats(files: list[FileNode]) -> dict[str, dict]:
    """
    Calculates language statistics from scanned files.

    Returns:
        Dict mapping language to {file_count, line_count, percentage}
    """
    stats: dict[str, dict] = {}
    total_lines = 0

    for file in files:
        lang = file.language
        if lang not in stats:
            stats[lang] = {"file_count": 0, "line_count": 0}
        stats[lang]["file_count"] += 1
        stats[lang]["line_count"] += file.line_count
        total_lines += file.line_count

    # Calculate percentages
    for lang in stats:
        if total_lines > 0:
            stats[lang]["percentage"] = round(
                stats[lang]["line_count"] / total_lines * 100, 1
            )
        else:
            stats[lang]["percentage"] = 0

    return stats