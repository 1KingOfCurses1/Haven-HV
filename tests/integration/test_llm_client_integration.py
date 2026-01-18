"""
Integration Tests for LLM Client
================================

These tests use REAL API calls and will consume API tokens.
Only run during deployment verification.

Run with: pytest tests/integration/ -m integration -v
Skip with: pytest tests/ -m "not integration"

Prerequisites:
- Set GEMINI_API_KEY environment variable (or LLM_API_KEY)
- Set ANTHROPIC_API_KEY for Anthropic tests (optional)
"""

import pytest
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.llm_client import LLMClient, LLMOptions, LLMResponse, LLMError


# Skip all tests if no API key is set
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY")),
        reason="GEMINI_API_KEY not set"
    )
]


class TestLLMClientRealAPI:
    """Integration tests for LLM client with real API calls."""
    
    @pytest.fixture
    def client(self):
        """Create a real LLM client."""
        return LLMClient()
    
    @pytest.mark.asyncio
    async def test_simple_completion(self, client):
        """Test basic completion with real API."""
        response = await client.complete(
            prompt="Say 'hello' and nothing else.",
            options=LLMOptions(
                max_tokens=10,
                temperature=0
            )
        )
        
        assert isinstance(response, LLMResponse)
        assert "hello" in response.content.lower()
        assert response.tokens_used > 0
        assert response.model != ""
    
    @pytest.mark.asyncio
    async def test_completion_with_system_prompt(self, client):
        """Test completion with system prompt."""
        response = await client.complete_with_system(
            system="You are a helpful assistant that responds in exactly 3 words.",
            user="What is Python?",
            options=LLMOptions(max_tokens=20, temperature=0)
        )
        
        assert isinstance(response, LLMResponse)
        assert len(response.content.strip()) > 0
        assert response.tokens_used > 0
    
    @pytest.mark.asyncio
    async def test_json_mode_response(self, client):
        """Test JSON mode returns valid JSON."""
        result = await client.complete_json(
            prompt="""Return a JSON object with:
            - name: "test"
            - value: 42""",
            options=LLMOptions(max_tokens=50, temperature=0)
        )
        
        assert isinstance(result, dict)
        assert "name" in result
        assert "value" in result
        assert result["name"] == "test"
        assert result["value"] == 42
    
    @pytest.mark.asyncio
    async def test_json_mode_with_schema(self, client):
        """Test JSON mode with schema validation."""
        schema = {
            "required": ["title", "score"],
            "properties": {
                "title": {"type": "string"},
                "score": {"type": "integer"}
            }
        }
        
        result = await client.complete_json(
            prompt="""Return a JSON object with:
            - title: a movie name
            - score: a rating from 1-10""",
            schema=schema,
            options=LLMOptions(max_tokens=50, temperature=0)
        )
        
        assert isinstance(result, dict)
        assert "title" in result
        assert "score" in result
        assert isinstance(result["title"], str)
        assert isinstance(result["score"], int)
    
    @pytest.mark.asyncio
    async def test_code_analysis_prompt(self, client):
        """Test code analysis capability."""
        code = """
def calculate_sum(numbers):
    total = 0
    for n in numbers:
        total += n
    return total
"""
        response = await client.complete_with_system(
            system="You are a code analyzer. Be brief.",
            user=f"What does this function do?\n{code}",
            options=LLMOptions(max_tokens=100, temperature=0)
        )
        
        assert isinstance(response, LLMResponse)
        # Should mention sum or adding
        content_lower = response.content.lower()
        assert "sum" in content_lower or "add" in content_lower or "total" in content_lower
    
    @pytest.mark.asyncio
    async def test_token_usage_tracking(self, client):
        """Test that token usage is properly tracked."""
        response = await client.complete(
            prompt="Count to five.",
            options=LLMOptions(max_tokens=50, temperature=0)
        )
        
        assert response.prompt_tokens > 0
        assert response.completion_tokens > 0
        assert response.tokens_used == response.prompt_tokens + response.completion_tokens
    
    @pytest.mark.asyncio
    async def test_low_temperature_consistency(self, client):
        """Test that temperature=0 gives consistent results."""
        prompt = "What is 2+2? Answer with just the number."
        options = LLMOptions(max_tokens=10, temperature=0)
        
        response1 = await client.complete(prompt, options)
        response2 = await client.complete(prompt, options)
        
        # Should get same answer with temperature=0
        assert "4" in response1.content
        assert "4" in response2.content
    
    @pytest.mark.asyncio
    async def test_stop_sequences(self, client):
        """Test stop sequences work correctly."""
        response = await client.complete(
            prompt="Count: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10",
            options=LLMOptions(
                max_tokens=50,
                temperature=0,
                stop_sequences=["5"]
            )
        )
        
        # Should stop before or at 5
        assert "6" not in response.content or response.finish_reason == "stop"


class TestLLMClientErrors:
    """Test error handling with real API."""
    
    @pytest.fixture
    def client(self):
        return LLMClient()
    
    @pytest.mark.asyncio
    async def test_handles_long_context(self, client):
        """Test handling of context that's too long."""
        # Create very long prompt
        very_long_prompt = "a " * 100000  # Way over context limit
        
        with pytest.raises(LLMError):
            await client.complete(
                prompt=very_long_prompt,
                options=LLMOptions(max_tokens=10)
            )


class TestLLMClientCostTracking:
    """Test cost estimation accuracy."""
    
    @pytest.fixture
    def client(self):
        return LLMClient()
    
    @pytest.mark.asyncio
    async def test_cost_estimation_matches_usage(self, client):
        """Verify cost estimation is reasonable."""
        from utils.token_utils import estimate_cost
        
        response = await client.complete(
            prompt="Hello!",
            options=LLMOptions(max_tokens=20, temperature=0)
        )
        
        estimated_cost = estimate_cost(
            response.prompt_tokens,
            response.completion_tokens,
            model=response.model
        )
        
        # Just verify it returns a non-negative cost
        assert estimated_cost >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
