# Integration Tests

This directory contains integration tests that make real API calls.

## ⚠️ WARNING
These tests will consume API tokens! Only run during deployment verification.

## Running Tests

### Skip Integration Tests (Default)
```bash
pytest tests/ -m "not integration"
```

### Run Only Integration Tests
```bash
# Set your API key first (Windows)
set GEMINI_API_KEY=your-gemini-api-key

# Or Linux/Mac
export GEMINI_API_KEY="your-gemini-api-key"

# Run integration tests
pytest tests/integration/ -m integration -v
```

### Run All Tests Including Integration
```bash
set GEMINI_API_KEY=your-gemini-api-key
pytest tests/ -v
```

## Test Files

| File | Description | API Used | Tests |
|------|-------------|----------|-------|
| `test_llm_client_integration.py` | LLM API call tests | Gemini | 10 |
| `test_retrieval_integration.py` | Embedding & vector search | Gemini Embeddings | 12 |
| `test_refactor_planner_integration.py` | Full refactoring pipeline | Gemini | 12 |

## Prerequisites

1. **Set environment variables:**
   ```bash
   # Windows
   set GEMINI_API_KEY=your-gemini-api-key
   
   # Or set as LLM_API_KEY (alternative)
   set LLM_API_KEY=your-gemini-api-key
   
   # Linux/Mac
   export GEMINI_API_KEY="your-gemini-api-key"
   ```

2. **Install all dependencies:**
   ```bash
   pip install pytest pytest-asyncio pydantic pydantic-settings google-generativeai chromadb sqlalchemy aiosqlite tiktoken
   ```

   Or install from requirements.txt:
   ```bash
   pip install -r requirements.txt
   ```

## Estimated Token Usage

| Test Suite | Approximate Tokens | Est. Cost |
|------------|-------------------|-----------|
| LLM Client Tests | ~2,000 tokens | Free tier |
| Retrieval Tests | ~5,000 tokens | Free tier |
| Refactor Planner Tests | ~10,000 tokens | Free tier |
| **Total** | **~17,000 tokens** | **Free tier** |

*Gemini has a generous free tier. Check [Google AI Studio](https://aistudio.google.com/) for current limits.*

## CI/CD Integration

In your CI pipeline:

### Stage 1: Unit Tests (Always)
```bash
pytest tests/ -m "not integration" --ignore=tests/integration/
```

### Stage 2: Integration Tests (Optional - with secrets)
```bash
pytest tests/integration/ -m integration -v
```

## Test Categories

### Unit Tests (190 tests - No API needed)
| File | Tests | Coverage |
|------|-------|----------|
| `test_token_utils.py` | 31 | Token counting, truncation, cost estimation |
| `test_chunk_utils.py` | 33 | Code chunking, entity splitting, merging |
| `test_refactor_models.py` | 34 | Pydantic models, enums, helper methods |
| `test_prompts.py` | 32 | Prompt templates, formatting, detection |
| `test_llm_client.py` | 28 | LLM client (mocked), validation |
| `test_risk_calculator.py` | 32 | Risk scoring, pattern detection |

### Integration Tests (34 tests - API required)
| Category | Tests | Description |
|----------|-------|-------------|
| LLM Client | 10 | Real completions, JSON mode, code analysis |
| Retrieval | 12 | Semantic search, embedding similarity |
| Refactor Planner | 12 | Full pipeline from request to plan |

## Running for Deployment

Before deploying to production, run the full test suite:

```bash
# 1. Run all unit tests (should all pass)
pytest tests/ -m "not integration" -v

# 2. Set your API key
set GEMINI_API_KEY=your-gemini-api-key

# 3. Run integration tests
pytest tests/integration/ -m integration -v

# 4. Expected result: 224 tests passed (190 unit + 34 integration)
```
