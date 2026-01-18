"""
Tests for ai/llm_client.py

Comprehensive tests for LLM client without making actual API calls.
"""

import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.llm_client import (
    LLMOptions, LLMResponse, LLMClient, MockLLMClient,
    LLMError, LLMRateLimitError, LLMContextLengthError, LLMAPIError
)


class TestLLMOptions:
    """Tests for LLMOptions dataclass."""
    
    def test_default_values(self):
        """Should have sensible defaults."""
        options = LLMOptions()
        assert options.model is None
        assert options.temperature == 0.3
        assert options.max_tokens == 2000
        assert options.system_prompt is None
        assert options.json_mode is False
        assert options.stop_sequences == []
    
    def test_custom_values(self):
        """Should accept custom values."""
        options = LLMOptions(
            model="gpt-4",
            temperature=0.7,
            max_tokens=1000,
            system_prompt="You are helpful",
            json_mode=True,
            stop_sequences=["END"]
        )
        assert options.model == "gpt-4"
        assert options.temperature == 0.7
        assert options.max_tokens == 1000
        assert options.json_mode is True


class TestLLMResponse:
    """Tests for LLMResponse model."""
    
    def test_creation(self):
        """Should create response correctly."""
        response = LLMResponse(
            content="Hello world",
            tokens_used=10,
            prompt_tokens=5,
            completion_tokens=5,
            model="gpt-4",
            finish_reason="stop"
        )
        assert response.content == "Hello world"
        assert response.tokens_used == 10
    
    def test_default_values(self):
        """Should have default values."""
        response = LLMResponse(content="Test")
        assert response.tokens_used == 0
        assert response.model == ""
        assert response.finish_reason == ""


class TestLLMExceptions:
    """Tests for LLM exception classes."""
    
    def test_rate_limit_error(self):
        """Should create rate limit error."""
        error = LLMRateLimitError("Rate limited")
        assert isinstance(error, LLMError)
        assert "Rate limited" in str(error)
    
    def test_context_length_error(self):
        """Should create context length error."""
        error = LLMContextLengthError("Too long")
        assert isinstance(error, LLMError)
    
    def test_api_error(self):
        """Should create API error."""
        error = LLMAPIError("API failed")
        assert isinstance(error, LLMError)


class TestLLMClient:
    """Tests for LLMClient class."""
    
    def test_initialization(self):
        """Should initialize correctly."""
        client = LLMClient()
        assert client._openai_client is None
        assert client._anthropic_client is None
    
    def test_count_tokens_estimation(self):
        """Should estimate token count."""
        client = LLMClient()
        
        # Test basic estimation
        text = "Hello world, this is a test."  # ~28 chars
        tokens = client.count_tokens(text)
        
        # Should be roughly chars/4
        assert 5 <= tokens <= 10
    
    def test_count_tokens_empty(self):
        """Should handle empty string."""
        client = LLMClient()
        assert client.count_tokens("") == 0
    
    def test_truncate_to_tokens_short(self):
        """Should not truncate short text."""
        client = LLMClient()
        text = "Hello"
        result = client.truncate_to_tokens(text, max_tokens=100)
        assert result == text
    
    def test_truncate_to_tokens_long(self):
        """Should truncate long text."""
        client = LLMClient()
        text = "x" * 1000
        result = client.truncate_to_tokens(text, max_tokens=10)
        assert len(result) < len(text)
    
    def test_validate_json_schema_required_fields(self):
        """Should validate required fields."""
        client = LLMClient()
        
        schema = {
            "required": ["name", "value"]
        }
        
        # Valid data
        client._validate_json_schema({"name": "test", "value": 123}, schema)
        
        # Missing field should raise
        with pytest.raises(LLMError):
            client._validate_json_schema({"name": "test"}, schema)
    
    def test_validate_json_schema_types(self):
        """Should validate field types."""
        client = LLMClient()
        
        schema = {
            "properties": {
                "name": {"type": "string"},
                "count": {"type": "integer"}
            }
        }
        
        # Valid types
        client._validate_json_schema({"name": "test", "count": 5}, schema)
        
        # Wrong type should raise
        with pytest.raises(LLMError):
            client._validate_json_schema({"name": 123}, schema)
    
    def test_validate_type_string(self):
        """Should validate string type."""
        client = LLMClient()
        client._validate_type("hello", "string", "field")
        
        with pytest.raises(LLMError):
            client._validate_type(123, "string", "field")
    
    def test_validate_type_number(self):
        """Should validate number type."""
        client = LLMClient()
        client._validate_type(123, "number", "field")
        client._validate_type(123.5, "number", "field")
        
        with pytest.raises(LLMError):
            client._validate_type("hello", "number", "field")
    
    def test_validate_type_boolean(self):
        """Should validate boolean type."""
        client = LLMClient()
        client._validate_type(True, "boolean", "field")
        client._validate_type(False, "boolean", "field")
        
        with pytest.raises(LLMError):
            client._validate_type(1, "boolean", "field")
    
    def test_validate_type_array(self):
        """Should validate array type."""
        client = LLMClient()
        client._validate_type([1, 2, 3], "array", "field")
        
        with pytest.raises(LLMError):
            client._validate_type({"a": 1}, "array", "field")
    
    def test_validate_type_object(self):
        """Should validate object type."""
        client = LLMClient()
        client._validate_type({"a": 1}, "object", "field")
        
        with pytest.raises(LLMError):
            client._validate_type([1, 2], "object", "field")


class TestMockLLMClient:
    """Tests for MockLLMClient class."""
    
    @pytest.mark.asyncio
    async def test_returns_mock_response(self):
        """Should return mock response without API call."""
        client = MockLLMClient()
        response = await client.complete("Hello")
        
        assert isinstance(response, LLMResponse)
        assert len(response.content) > 0
        assert response.model == "mock-model"
    
    @pytest.mark.asyncio
    async def test_set_responses(self):
        """Should use set responses."""
        client = MockLLMClient()
        client.set_responses(["Response 1", "Response 2"])
        
        r1 = await client.complete("Q1")
        r2 = await client.complete("Q2")
        
        assert r1.content == "Response 1"
        assert r2.content == "Response 2"
    
    @pytest.mark.asyncio
    async def test_cycles_through_responses(self):
        """Should cycle through responses."""
        client = MockLLMClient()
        client.set_responses(["A", "B"])
        
        r1 = await client.complete("Q1")
        r2 = await client.complete("Q2")
        r3 = await client.complete("Q3")
        
        assert r1.content == "A"
        assert r2.content == "B"
        assert r3.content == "A"  # Cycles back
    
    @pytest.mark.asyncio
    async def test_tracks_call_count(self):
        """Should track number of calls."""
        client = MockLLMClient()
        
        await client.complete("Q1")
        await client.complete("Q2")
        await client.complete("Q3")
        
        assert client._call_count == 3


class TestLLMClientIntegration:
    """Integration tests for LLMClient (without real API calls)."""
    
    @pytest.mark.asyncio
    async def test_complete_with_system_uses_options(self):
        """complete_with_system should set system_prompt in options."""
        # We can't test actual API calls, but we can verify the method exists
        client = LLMClient()
        
        # Verify method exists and accepts correct parameters
        import inspect
        sig = inspect.signature(client.complete_with_system)
        params = list(sig.parameters.keys())
        
        assert "system" in params
        assert "user" in params
        assert "options" in params
    
    @pytest.mark.asyncio
    async def test_complete_json_method_exists(self):
        """complete_json should exist with correct signature."""
        client = LLMClient()
        
        import inspect
        sig = inspect.signature(client.complete_json)
        params = list(sig.parameters.keys())
        
        assert "prompt" in params
        assert "schema" in params
        assert "options" in params


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
