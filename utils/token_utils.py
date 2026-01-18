"""
Token Utilities
===============

Helper functions for token counting and text truncation.

This module provides utilities for working with tokens in the context of LLM
interactions. It handles token counting, text truncation, and cost estimation.

KEY CONCEPTS:
-------------
1. Tokens: The basic units that LLMs process. Not the same as words.
   - English: ~4 characters per token
   - Code: ~3 characters per token (more syntax)
2. Context Windows: Maximum tokens an LLM can process at once
3. Token Limits: Staying within limits to avoid errors/truncation

FUNCTIONS:
----------
- count_tokens(): Estimate token count for text
- truncate_to_tokens(): Truncate text to fit token limit
- estimate_cost(): Calculate API cost based on tokens
- fits_in_context(): Check if text fits in context window

USAGE EXAMPLE:
--------------
    from utils.token_utils import count_tokens, truncate_to_tokens
    
    text = "def hello(): print('world')"
    tokens = count_tokens(text)
    print(f"Token count: {tokens}")
    
    # Truncate if needed
    truncated = truncate_to_tokens(long_text, max_tokens=1000)

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional


# Token estimation constants
CHARS_PER_TOKEN_TEXT = 4.0  # Average for English text
CHARS_PER_TOKEN_CODE = 3.0  # Code tends to have more symbols/shorter words

# Model context window sizes
MODEL_CONTEXT_WINDOWS = {
    "gpt-4": 8192,
    "gpt-4-turbo": 128000,
    "gpt-4-turbo-preview": 128000,
    "gpt-4o": 128000,
    "gpt-3.5-turbo": 16385,
    "claude-3-opus": 200000,
    "claude-3-sonnet": 200000,
    "gemini-pro": 32000,
    "gemini-1.5-pro": 1000000,
}

# Pricing per 1K tokens (input/output)
MODEL_PRICING = {
    "gpt-4": {"input": 0.03, "output": 0.06},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-4-turbo-preview": {"input": 0.01, "output": 0.03},
    "gpt-4o": {"input": 0.005, "output": 0.015},
    "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
    "text-embedding-3-small": {"input": 0.00002, "output": 0.0},
}


def count_tokens(text: str, is_code: bool = False) -> int:
    """
    Estimates token count for a string.
    
    Uses simple heuristic based on character count.
    For more accurate counts, use tiktoken library with specific model.
    
    Args:
        text: The text to count tokens for
        is_code: If True, uses code-specific estimation (more tokens per char)
    
    Returns:
        Estimated number of tokens
    
    Note:
        This is an approximation. Actual token count depends on the
        specific tokenizer used by the model.
    """
    if not text:
        return 0
    
    chars_per_token = CHARS_PER_TOKEN_CODE if is_code else CHARS_PER_TOKEN_TEXT
    return int(len(text) / chars_per_token)


def count_tokens_accurate(text: str, model: str = "gpt-4") -> int:
    """
    Counts tokens using tiktoken for accurate results.
    
    Falls back to estimation if tiktoken is not available.
    
    Args:
        text: The text to count tokens for
        model: The model to use for tokenization
    
    Returns:
        Token count
    """
    try:
        import tiktoken
        
        # Get encoding for model
        try:
            encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            # Fall back to cl100k_base for newer models
            encoding = tiktoken.get_encoding("cl100k_base")
        
        return len(encoding.encode(text))
    except ImportError:
        # tiktoken not installed, use estimation
        return count_tokens(text, is_code=True)


def truncate_to_tokens(
    text: str, 
    max_tokens: int, 
    is_code: bool = False,
    suffix: str = "..."
) -> str:
    """
    Truncates text to fit within a token limit.
    
    Uses character-based estimation for efficiency.
    Tries to break at word/line boundaries when possible.
    
    Args:
        text: The text to truncate
        max_tokens: Maximum number of tokens allowed
        is_code: If True, uses code-specific estimation
        suffix: String to append when truncating (e.g., "...")
    
    Returns:
        Truncated text that fits within max_tokens
    """
    if not text:
        return text
    
    current_tokens = count_tokens(text, is_code)
    if current_tokens <= max_tokens:
        return text
    
    chars_per_token = CHARS_PER_TOKEN_CODE if is_code else CHARS_PER_TOKEN_TEXT
    
    # Calculate approximate character limit
    suffix_tokens = count_tokens(suffix, is_code) if suffix else 0
    target_tokens = max_tokens - suffix_tokens
    target_chars = int(target_tokens * chars_per_token)
    
    if target_chars <= 0:
        return suffix if suffix else ""
    
    # Truncate to approximate length
    truncated = text[:target_chars]
    
    # Try to find a good break point (newline or space)
    if is_code:
        # For code, prefer breaking at newlines
        last_newline = truncated.rfind('\n')
        if last_newline > target_chars * 0.8:  # Only if we keep 80%+
            truncated = truncated[:last_newline]
    else:
        # For text, prefer breaking at words
        last_space = truncated.rfind(' ')
        if last_space > target_chars * 0.9:
            truncated = truncated[:last_space]
    
    return truncated + suffix if suffix else truncated


def truncate_to_tokens_accurate(
    text: str,
    max_tokens: int,
    model: str = "gpt-4"
) -> str:
    """
    Truncates text to exactly fit token limit using tiktoken.
    
    More accurate but slower than the heuristic version.
    Falls back to heuristic if tiktoken unavailable.
    
    Args:
        text: The text to truncate
        max_tokens: Maximum tokens allowed
        model: Model to use for tokenization
    
    Returns:
        Truncated text
    """
    try:
        import tiktoken
        
        try:
            encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            encoding = tiktoken.get_encoding("cl100k_base")
        
        tokens = encoding.encode(text)
        if len(tokens) <= max_tokens:
            return text
        
        truncated_tokens = tokens[:max_tokens]
        return encoding.decode(truncated_tokens)
    except ImportError:
        return truncate_to_tokens(text, max_tokens)


def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    model: str = "gpt-4-turbo"
) -> float:
    """
    Estimates the API cost for a given number of tokens.
    
    Args:
        input_tokens: Number of input (prompt) tokens
        output_tokens: Number of output (completion) tokens
        model: The model being used
    
    Returns:
        Estimated cost in USD
    """
    pricing = MODEL_PRICING.get(model, {"input": 0.01, "output": 0.03})
    
    input_cost = (input_tokens / 1000) * pricing["input"]
    output_cost = (output_tokens / 1000) * pricing["output"]
    
    return input_cost + output_cost


def fits_in_context(
    text: str,
    model: str = "gpt-4-turbo",
    buffer_tokens: int = 1000
) -> bool:
    """
    Checks if text fits within a model's context window.
    
    Args:
        text: The text to check
        model: The model to check against
        buffer_tokens: Reserve tokens for response
    
    Returns:
        True if text fits, False otherwise
    """
    context_window = MODEL_CONTEXT_WINDOWS.get(model, 8192)
    token_count = count_tokens(text, is_code=True)
    
    return token_count <= (context_window - buffer_tokens)


def get_context_window(model: str) -> int:
    """
    Returns the context window size for a model.
    
    Args:
        model: Model name
    
    Returns:
        Context window size in tokens
    """
    return MODEL_CONTEXT_WINDOWS.get(model, 8192)


def split_into_chunks(
    text: str,
    max_tokens_per_chunk: int,
    overlap_tokens: int = 50,
    is_code: bool = False
) -> list[str]:
    """
    Splits text into chunks that fit within token limits.
    
    Useful for processing very long texts that exceed context windows.
    Includes overlap between chunks for context continuity.
    
    Args:
        text: The text to split
        max_tokens_per_chunk: Maximum tokens per chunk
        overlap_tokens: Tokens to overlap between chunks
        is_code: If True, uses code-specific estimation
    
    Returns:
        List of text chunks
    """
    if not text:
        return []
    
    total_tokens = count_tokens(text, is_code)
    if total_tokens <= max_tokens_per_chunk:
        return [text]
    
    chunks = []
    chars_per_token = CHARS_PER_TOKEN_CODE if is_code else CHARS_PER_TOKEN_TEXT
    
    chars_per_chunk = int(max_tokens_per_chunk * chars_per_token)
    overlap_chars = int(overlap_tokens * chars_per_token)
    
    start = 0
    while start < len(text):
        end = min(start + chars_per_chunk, len(text))
        
        # Find good break point
        if end < len(text):
            if is_code:
                # Break at newline for code
                newline_pos = text.rfind('\n', start + chars_per_chunk // 2, end)
                if newline_pos > start:
                    end = newline_pos + 1
            else:
                # Break at space for text
                space_pos = text.rfind(' ', start + chars_per_chunk // 2, end)
                if space_pos > start:
                    end = space_pos + 1
        
        chunks.append(text[start:end])
        
        # Move start, accounting for overlap
        start = end - overlap_chars if end < len(text) else len(text)
    
    return chunks


def format_token_usage(
    prompt_tokens: int,
    completion_tokens: int,
    model: str = "gpt-4-turbo"
) -> str:
    """
    Formats token usage information for display.
    
    Args:
        prompt_tokens: Number of prompt tokens used
        completion_tokens: Number of completion tokens used
        model: Model used
    
    Returns:
        Formatted string with usage info
    """
    total = prompt_tokens + completion_tokens
    cost = estimate_cost(prompt_tokens, completion_tokens, model)
    
    return (
        f"Tokens: {prompt_tokens:,} prompt + {completion_tokens:,} completion "
        f"= {total:,} total | Est. cost: ${cost:.4f}"
    )
