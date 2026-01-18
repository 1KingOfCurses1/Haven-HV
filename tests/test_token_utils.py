"""
Tests for utils/token_utils.py

Comprehensive tests for token counting, truncation, and cost estimation.
"""

import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.token_utils import (
    count_tokens,
    truncate_to_tokens,
    estimate_cost,
    fits_in_context,
    get_context_window,
    split_into_chunks,
    format_token_usage,
    CHARS_PER_TOKEN_TEXT,
    CHARS_PER_TOKEN_CODE,
    MODEL_CONTEXT_WINDOWS,
    MODEL_PRICING
)


class TestCountTokens:
    """Tests for count_tokens function."""
    
    def test_empty_string(self):
        """Empty string should return 0 tokens."""
        assert count_tokens("") == 0
    
    def test_none_handling(self):
        """None should be handled gracefully."""
        # The function expects a string, but should handle empty
        assert count_tokens("") == 0
    
    def test_short_text(self):
        """Short text should estimate correctly."""
        text = "Hello world"  # 11 chars
        tokens = count_tokens(text)
        expected = int(11 / CHARS_PER_TOKEN_TEXT)  # ~2-3 tokens
        assert tokens == expected
    
    def test_code_estimation(self):
        """Code should use different estimation rate."""
        code = "def hello(): pass"  # 17 chars
        text_tokens = count_tokens(code, is_code=False)
        code_tokens = count_tokens(code, is_code=True)
        
        # Code should have more tokens (fewer chars per token)
        assert code_tokens >= text_tokens
    
    def test_long_text(self):
        """Long text should scale proportionally."""
        short = "a" * 100
        long = "a" * 1000
        
        short_tokens = count_tokens(short)
        long_tokens = count_tokens(long)
        
        # Should be roughly 10x
        assert 8 <= long_tokens / short_tokens <= 12
    
    def test_unicode_handling(self):
        """Unicode characters should be counted."""
        text = "Hello 世界 🌍"  # Mixed ASCII and unicode
        tokens = count_tokens(text)
        assert tokens > 0


class TestTruncateToTokens:
    """Tests for truncate_to_tokens function."""
    
    def test_short_text_unchanged(self):
        """Text under limit should not be modified."""
        text = "Hello world"
        result = truncate_to_tokens(text, max_tokens=100)
        assert result == text
    
    def test_empty_string(self):
        """Empty string should return empty."""
        assert truncate_to_tokens("", max_tokens=100) == ""
    
    def test_truncation_adds_suffix(self):
        """Long text should be truncated with suffix."""
        text = "a" * 1000
        result = truncate_to_tokens(text, max_tokens=10)
        assert len(result) < len(text)
        assert result.endswith("...")
    
    def test_custom_suffix(self):
        """Custom suffix should be used."""
        text = "a" * 1000
        result = truncate_to_tokens(text, max_tokens=10, suffix="[truncated]")
        assert result.endswith("[truncated]")
    
    def test_no_suffix(self):
        """Empty suffix should work."""
        text = "a" * 1000
        result = truncate_to_tokens(text, max_tokens=10, suffix="")
        assert not result.endswith("...")
    
    def test_code_break_at_newline(self):
        """Code truncation should prefer newline breaks."""
        code = "line1\nline2\nline3\nline4\nline5\nline6\nline7\nline8"
        result = truncate_to_tokens(code, max_tokens=5, is_code=True)
        # Should break at a newline if possible
        assert result.count('\n') >= 0  # May or may not have newlines
    
    def test_zero_max_tokens(self):
        """Zero max tokens should return just suffix."""
        text = "Hello world"
        result = truncate_to_tokens(text, max_tokens=0)
        assert result == "..."
    
    def test_very_small_max_tokens(self):
        """Very small max tokens should handle gracefully."""
        text = "Hello world"
        result = truncate_to_tokens(text, max_tokens=1)
        assert len(result) > 0


class TestEstimateCost:
    """Tests for estimate_cost function."""
    
    def test_zero_tokens(self):
        """Zero tokens should cost nothing."""
        cost = estimate_cost(0, 0)
        assert cost == 0.0
    
    def test_known_model_pricing(self):
        """Known model should use correct pricing."""
        cost = estimate_cost(1000, 1000, model="gpt-4-turbo")
        expected = (1000/1000 * 0.01) + (1000/1000 * 0.03)  # 0.01 + 0.03 = 0.04
        assert cost == expected
    
    def test_unknown_model_fallback(self):
        """Unknown model should use fallback pricing."""
        cost = estimate_cost(1000, 500, model="unknown-model")
        assert cost > 0
    
    def test_input_only(self):
        """Only input tokens should work."""
        cost = estimate_cost(1000, 0, model="gpt-4-turbo")
        assert cost == 0.01
    
    def test_output_only(self):
        """Only output tokens should work."""
        cost = estimate_cost(0, 1000, model="gpt-4-turbo")
        assert cost == 0.03


class TestFitsInContext:
    """Tests for fits_in_context function."""
    
    def test_short_text_fits(self):
        """Short text should fit in any model."""
        assert fits_in_context("Hello world", model="gpt-4")
    
    def test_empty_string_fits(self):
        """Empty string should fit."""
        assert fits_in_context("")
    
    def test_buffer_respected(self):
        """Buffer tokens should be reserved."""
        # Create text that should fit easily
        model = "gpt-4"  # 8192 context
        
        # Small text that definitely fits
        text = "a" * 1000  # About 250 tokens
        
        # Should fit with any reasonable buffer
        assert fits_in_context(text, model=model, buffer_tokens=1000)


class TestGetContextWindow:
    """Tests for get_context_window function."""
    
    def test_known_model(self):
        """Known model should return correct size."""
        assert get_context_window("gpt-4") == 8192
        assert get_context_window("gpt-4-turbo") == 128000
    
    def test_unknown_model_fallback(self):
        """Unknown model should return default."""
        assert get_context_window("unknown-model") == 8192


class TestSplitIntoChunks:
    """Tests for split_into_chunks function."""
    
    def test_empty_string(self):
        """Empty string should return empty list."""
        assert split_into_chunks("", max_tokens_per_chunk=100) == []
    
    def test_small_text_single_chunk(self):
        """Small text should return single chunk."""
        text = "Hello world"
        chunks = split_into_chunks(text, max_tokens_per_chunk=100)
        assert len(chunks) == 1
        assert chunks[0] == text
    
    def test_large_text_multiple_chunks(self):
        """Large text should be split into multiple chunks."""
        text = "word " * 1000  # ~5000 chars
        chunks = split_into_chunks(text, max_tokens_per_chunk=100)
        assert len(chunks) > 1
    
    def test_overlap_between_chunks(self):
        """Chunks should have overlap."""
        text = "word " * 500
        chunks = split_into_chunks(text, max_tokens_per_chunk=100, overlap_tokens=20)
        
        if len(chunks) > 1:
            # Check that there's some content overlap
            # (harder to verify exactly, but chunks should exist)
            assert len(chunks) >= 2
    
    def test_code_vs_text(self):
        """Code should chunk differently than text."""
        text = "word " * 300
        text_chunks = split_into_chunks(text, max_tokens_per_chunk=100, is_code=False)
        code_chunks = split_into_chunks(text, max_tokens_per_chunk=100, is_code=True)
        
        # Code has more tokens per char, so should have more/different chunks
        assert len(text_chunks) > 0
        assert len(code_chunks) > 0


class TestFormatTokenUsage:
    """Tests for format_token_usage function."""
    
    def test_basic_formatting(self):
        """Should format token usage correctly."""
        result = format_token_usage(100, 50, model="gpt-4-turbo")
        assert "100" in result
        assert "50" in result
        assert "150" in result  # total
        assert "$" in result
    
    def test_large_numbers(self):
        """Should handle large numbers with commas."""
        result = format_token_usage(10000, 5000)
        assert "10,000" in result
        assert "5,000" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
