"""
Response Utilities
==================

Post-processing utilities for response length constraints.

USAGE:
------
    from utils.response_utils import count_sentences, enforce_sentence_limit
    
    # Count sentences
    count = count_sentences("Hello. How are you?")  # Returns 2
    
    # Enforce limit
    text = enforce_sentence_limit(long_text, max_sentences=3)

Author: Shan Truong
Last Edited: 2026-01-18
"""

import re
from typing import Optional


def count_sentences(text: str) -> int:
    """
    Count the number of sentences in text.
    
    Uses a simple regex split on sentence-ending punctuation.
    
    Args:
        text: Input text
        
    Returns:
        Number of sentences
    """
    if not text or not text.strip():
        return 0
    
    # Split on sentence-ending punctuation followed by space or end
    # This handles: "Hello. World!" → 2 sentences
    sentences = re.split(r'[.!?]+(?:\s+|$)', text.strip())
    
    # Filter out empty strings
    sentences = [s.strip() for s in sentences if s.strip()]
    
    return len(sentences)


def enforce_sentence_limit(text: str, max_sentences: int) -> str:
    """
    Truncate text to a maximum number of sentences.
    
    Args:
        text: Input text
        max_sentences: Maximum sentences to keep
        
    Returns:
        Truncated text with at most max_sentences
    """
    if not text or max_sentences <= 0:
        return text
    
    # Find sentence boundaries
    # Match: content + sentence-ending punctuation
    pattern = r'[^.!?]*[.!?]+'
    matches = re.findall(pattern, text)
    
    if len(matches) <= max_sentences:
        return text
    
    # Take first N sentences
    result = ''.join(matches[:max_sentences]).strip()
    
    return result


def detect_length_request(text: str) -> Optional[int]:
    """
    Detect if user is requesting a specific number of sentences.
    
    Args:
        text: User's message
        
    Returns:
        Requested sentence count or None
    """
    text_lower = text.lower()
    
    # Pattern: "in N sentences", "in N-M sentences"
    match = re.search(r'in\s+(\d+)(?:\s*-\s*(\d+))?\s+sentences?', text_lower)
    if match:
        # If range given, use upper bound
        if match.group(2):
            return int(match.group(2))
        return int(match.group(1))
    
    # Pattern: "one sentence"
    if 'one sentence' in text_lower:
        return 1
    
    return None


def is_brevity_requested(text: str) -> bool:
    """
    Check if user requested a brief response.
    
    Args:
        text: User's message
        
    Returns:
        True if brevity was requested
    """
    brevity_keywords = [
        'briefly', 'brief', 'short', 'concise', 'tldr', 'tl;dr',
        'quick', 'summary', 'summarize', 'in short'
    ]
    
    text_lower = text.lower()
    return any(kw in text_lower for kw in brevity_keywords)


async def compress_response(
    text: str,
    target_sentences: int,
    llm_client
) -> str:
    """
    Use LLM to compress text to target sentence count.
    
    Only use this if simple truncation would lose important info.
    
    Args:
        text: Original response text
        target_sentences: Target number of sentences
        llm_client: LLM client instance
        
    Returns:
        Compressed text
    """
    if count_sentences(text) <= target_sentences:
        return text
    
    prompt = f"""Rewrite the following text into exactly {target_sentences} sentences.
Keep the most important information. Be direct and concise.

Original text:
{text}

Rewritten ({target_sentences} sentences):"""

    try:
        from ai.llm_client import LLMOptions
        response = await llm_client.complete(
            prompt,
            LLMOptions(
                max_tokens=500,
                temperature=0.3
            )
        )
        return response.content.strip()
    except Exception as e:
        # Fallback to simple truncation
        print(f"[ResponseUtils] Compression failed: {e}")
        return enforce_sentence_limit(text, target_sentences)
