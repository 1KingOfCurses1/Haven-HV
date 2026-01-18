"""
Integration Tests - Configuration
=================================

Pytest configuration for integration tests.
Provides fixtures and markers for API-based tests.
"""

import pytest
import os


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests that use real APIs"
    )
    config.addinivalue_line(
        "markers", "slow: marks tests as slow running"
    )
    config.addinivalue_line(
        "markers", "api: marks tests that make external API calls"
    )


def pytest_collection_modifyitems(config, items):
    """Skip integration tests by default unless explicitly requested."""
    if config.getoption("-m"):
        # User specified markers, don't modify
        return
    
    # By default, skip integration tests unless -m integration is specified
    skip_integration = pytest.mark.skip(reason="Integration tests skipped by default. Use -m integration to run.")
    
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip_integration)


@pytest.fixture(scope="session")
def api_key_available():
    """Check if API key is available."""
    return bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY"))


@pytest.fixture(scope="session")
def gemini_api_key():
    """Get Gemini API key from environment."""
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY")
    if not key:
        pytest.skip("GEMINI_API_KEY not set")
    return key


@pytest.fixture(scope="session")
def openai_api_key():
    """Get OpenAI API key from environment (optional, for OpenAI-specific tests)."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        pytest.skip("OPENAI_API_KEY not set")
    return key


@pytest.fixture(scope="session")
def anthropic_api_key():
    """Get Anthropic API key from environment."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        pytest.skip("ANTHROPIC_API_KEY not set")
    return key
