"""
Hash Utilities
==============

Helper functions for hashing content and generating unique identifiers.

This module provides utility functions for creating content hashes
and unique identifiers used throughout the codebase:

- SHA256 hashing for file content (change detection, caching)
- UUID generation for database primary keys
- File hashing for integrity verification

Key Functions:
    hash_content(content): Returns SHA256 hash of string content
    hash_file(file_path): Returns SHA256 hash of file contents
    generate_id(): Generates a unique UUID4 string

Usage:
    from utils.hash_utils import hash_content, generate_id
    
    # Hash content for change detection
    content_hash = hash_content("def hello(): pass")
    
    # Generate unique ID
    unique_id = generate_id()

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import hashlib
import uuid


def hash_content(content: str) -> str:
    """
    Returns SHA256 hash of content as hex string.
    
    Used for cache invalidation and change detection.
    Allows detecting when file content has changed without
    comparing the full content.
    
    Args:
        content: String content to hash
    
    Returns:
        64-character hexadecimal hash string
    
    Example:
        >>> hash_content("hello world")
        'b94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9'
    """
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def hash_file(file_path: str) -> str:
    """
    Returns SHA256 hash of file contents.
    
    Reads the file and computes its hash. Useful for
    verifying file integrity or detecting changes.
    
    Args:
        file_path: Path to the file to hash
    
    Returns:
        64-character hexadecimal hash string
    
    Raises:
        FileNotFoundError: If file doesn't exist
        IOError: If file cannot be read
    """
    with open(file_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def generate_id() -> str:
    """
    Generates a unique ID using UUID4.
    
    Creates a random UUID suitable for use as a database
    primary key or unique identifier.
    
    Returns:
        String representation of UUID4
    
    Example:
        >>> generate_id()
        'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
    """
    return str(uuid.uuid4())