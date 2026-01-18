"""
LLM Client
==========

Wrapper for LLM API calls (OpenAI, Anthropic, or Gemini).

FUNCTIONALITY:
- Unified interface for different LLM providers
- Handle rate limiting and retries
- Token counting and context management
- Structured output parsing
- Streaming support (optional)

SUPPORTED PROVIDERS:
- OpenAI (gpt-4, gpt-4-turbo, gpt-3.5-turbo)
- Anthropic (claude-3-opus, claude-3-sonnet)
- Google (gemini-pro, gemini-1.5-pro)

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import asyncio
import json
from dataclasses import dataclass, field
from typing import Optional, AsyncGenerator
from pydantic import BaseModel

from core.config import config


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class LLMOptions:
    """Options for LLM completion requests."""
    model: Optional[str] = None
    temperature: float = 0.3  # Lower for code tasks
    max_tokens: int = 2000
    system_prompt: Optional[str] = None
    json_mode: bool = False
    stop_sequences: list[str] = field(default_factory=list)
    use_long_context: bool = False  # Use Gemini 1.5 Pro (1M tokens)


class LLMResponse(BaseModel):
    """Response from LLM completion."""
    content: str
    tokens_used: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""
    finish_reason: str = ""


# =============================================================================
# EXCEPTIONS
# =============================================================================

class LLMError(Exception):
    """Base exception for LLM errors."""
    pass


class LLMRateLimitError(LLMError):
    """Raised when rate limited."""
    pass


class LLMContextLengthError(LLMError):
    """Raised when prompt exceeds context window."""
    pass


class LLMAPIError(LLMError):
    """Generic API error."""
    pass


# =============================================================================
# LLM CLIENT
# =============================================================================

class LLMClient:
    """
    Unified client for LLM API calls.
    
    Supports OpenAI, Anthropic, and Google Gemini.
    Handles retries, rate limiting, and error normalization.
    """
    
    def __init__(self):
        self._openai_client = None
        self._anthropic_client = None
        self._gemini_client = None
        self._provider = config.llm.provider
        self._default_model = config.llm.model
    
    async def _get_openai_client(self):
        """Lazy initialization of OpenAI client."""
        if self._openai_client is None:
            try:
                from openai import AsyncOpenAI
                self._openai_client = AsyncOpenAI(api_key=config.llm.api_key)
            except ImportError:
                raise LLMError("OpenAI package not installed")
            except Exception as e:
                raise LLMError(f"Failed to initialize OpenAI client: {e}")
        return self._openai_client
    
    async def _get_anthropic_client(self):
        """Lazy initialization of Anthropic client."""
        if self._anthropic_client is None:
            try:
                from anthropic import AsyncAnthropic
                self._anthropic_client = AsyncAnthropic(api_key=config.llm.api_key)
            except ImportError:
                raise LLMError("Anthropic package not installed")
            except Exception as e:
                raise LLMError(f"Failed to initialize Anthropic client: {e}")
        return self._anthropic_client
    
    def _get_gemini_client(self):
        """Lazy initialization of Gemini client using new google.genai SDK."""
        if self._gemini_client is None:
            try:
                from google import genai
                self._gemini_client = genai.Client(api_key=config.llm.api_key)
            except ImportError:
                raise LLMError("google-genai package not installed. Run: pip install google-genai")
            except Exception as e:
                raise LLMError(f"Failed to initialize Gemini client: {e}")
        return self._gemini_client
    
    async def complete(
        self,
        prompt: str,
        options: Optional[LLMOptions] = None
    ) -> LLMResponse:
        """
        Main entry point. Sends prompt to LLM and returns response.
        Handles retries on rate limit or transient errors.
        
        Args:
            prompt: The prompt to send to the LLM
            options: Temperature, max_tokens, etc.
        
        Returns:
            LLMResponse with content and token usage
        """
        options = options or LLMOptions()
        model = options.model or self._default_model
        
        # Retry logic with exponential backoff
        max_retries = 3
        for attempt in range(max_retries):
            try:
                if self._provider == "gemini" or model.startswith("gemini"):
                    return await self._complete_gemini(prompt, options, model)
                elif self._provider == "openai" or model.startswith("gpt"):
                    return await self._complete_openai(prompt, options, model)
                elif self._provider == "anthropic" or model.startswith("claude"):
                    return await self._complete_anthropic(prompt, options, model)
                else:
                    # Default to Gemini
                    return await self._complete_gemini(prompt, options, model)
            
            except LLMRateLimitError:
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) * 1  # 1, 2, 4 seconds
                    await asyncio.sleep(wait_time)
                else:
                    raise
            except LLMContextLengthError:
                raise  # Don't retry on context length errors
            except Exception as e:
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)
                else:
                    raise LLMAPIError(f"LLM request failed: {e}")
    
    async def complete_with_system(
        self,
        system: str,
        user: str,
        options: Optional[LLMOptions] = None
    ) -> LLMResponse:
        """
        Sends system + user message pair. Better for instruction following.
        
        Args:
            system: System message with instructions
            user: User message/prompt
            options: LLM options
        
        Returns:
            LLMResponse
        """
        options = options or LLMOptions()
        options.system_prompt = system
        return await self.complete(user, options)
    
    async def complete_with_full_context(
        self,
        full_repo_content: str,
        question: str,
        options: Optional[LLMOptions] = None
    ) -> LLMResponse:
        """
        Analyze entire repository content using Gemini 1.5 Pro's long context.
        Bypasses RAG for small-to-medium repos (< 500K tokens).
        
        This is the "wow" feature for the Gemini API prize - we fit the entire
        repo into the 1M token context window for global reasoning.
        
        Args:
            full_repo_content: Complete repository content with file paths
            question: The user's question about the codebase
            options: LLM options (model will be overridden to use long_context_model)
        
        Returns:
            LLMResponse with comprehensive answer referencing the full codebase
        """
        options = options or LLMOptions()
        options.model = config.llm.long_context_model  # gemini-1.5-pro
        options.use_long_context = True
        options.max_tokens = 8192  # Allow longer responses for detailed analysis
        
        system = """You are Haven, an expert AI Staff Engineer analyzing a complete codebase.
        
The user has provided their ENTIRE repository content below. You have full visibility into every file.

Your task:
1. Analyze the codebase comprehensively
2. Answer the user's question with specific, accurate details
3. Reference specific files and line numbers using the format [filename:line]
4. Explain architectural decisions and patterns you observe
5. Be confident - you can see everything, no need to hedge

Remember: You're a senior engineer who has just read the entire codebase. Give insights that demonstrate deep understanding."""
        
        prompt = f"""## Complete Repository Content

{full_repo_content}

---

## Question

{question}

---

Provide a detailed, authoritative answer. Reference specific files using [filename:lineN] format."""
        
        return await self.complete_with_system(system, prompt, options)
    
    async def complete_json(
        self,
        prompt: str,
        schema: Optional[dict] = None,
        options: Optional[LLMOptions] = None
    ) -> dict:
        """
        Forces JSON output and parses it. Validates against schema.
        Retries if JSON is invalid.
        
        Args:
            prompt: The prompt to send
            schema: Optional JSON schema for validation
            options: LLM options
        
        Returns:
            Parsed JSON dictionary
        """
        options = options or LLMOptions()
        options.json_mode = True
        
        # Add JSON instruction to prompt
        json_prompt = prompt + "\n\nRespond with valid JSON only."
        
        max_retries = 2
        for attempt in range(max_retries):
            response = await self.complete(json_prompt, options)
            
            try:
                # Extract JSON from response
                content = response.content.strip()
                
                # Handle markdown code blocks
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                parsed = json.loads(content.strip())
                
                # Validate against schema if provided
                if schema:
                    self._validate_json_schema(parsed, schema)
                
                return parsed
            
            except json.JSONDecodeError as e:
                if attempt < max_retries - 1:
                    # Retry with more explicit instruction
                    json_prompt = (
                        prompt + 
                        "\n\nIMPORTANT: Your response MUST be valid JSON. "
                        "Do not include any text before or after the JSON."
                    )
                else:
                    raise LLMError(f"Failed to parse JSON response: {e}")
        
    
    async def summarize(self, text: str, max_words: int = 150) -> str:
        """
        Summarizes the given text into a concise paragraph.
        Used for conversation memory management.
        """
        prompt = (
            f"Please provide a concise but comprehensive summary of the following conversation history. "
            f"Focus on the main topics discussed, decisions made, and key code entities mentioned. "
            f"Keep it under {max_words} words.\n\n"
            f"CONVERSATION:\n{text}\n\n"
            f"SUMMARY:"
        )
        
        try:
            response = await self.complete(
                prompt,
                LLMOptions(
                    system_prompt="You are an expert technical assistant that summarizes chat history.",
                    temperature=0.2,
                    max_tokens=300
                )
            )
            return response.content
        except Exception as e:
            print(f"Summarization failed: {e}")
            # Fallback to truncated text
            return text[:500] + "..."
    
    def count_tokens(self, text: str) -> int:
        """
        Estimates token count for a string.
        Uses tiktoken for OpenAI, approximation for others.
        
        Args:
            text: The text to count tokens for
        
        Returns:
            Estimated token count
        """
        try:
            import tiktoken
            
            model = self._default_model
            try:
                encoding = tiktoken.encoding_for_model(model)
            except KeyError:
                encoding = tiktoken.get_encoding("cl100k_base")
            
            return len(encoding.encode(text))
        except ImportError:
            # Fallback: ~4 characters per token
            return len(text) // 4
    
    def truncate_to_tokens(self, text: str, max_tokens: int) -> str:
        """
        Truncates text to fit within token limit.
        
        Args:
            text: The text to truncate
            max_tokens: Maximum allowed tokens
        
        Returns:
            Truncated text
        """
        try:
            import tiktoken
            
            model = self._default_model
            try:
                encoding = tiktoken.encoding_for_model(model)
            except KeyError:
                encoding = tiktoken.get_encoding("cl100k_base")
            
            tokens = encoding.encode(text)
            if len(tokens) <= max_tokens:
                return text
            
            return encoding.decode(tokens[:max_tokens])
        except ImportError:
            # Fallback: character-based truncation
            char_limit = max_tokens * 4
            if len(text) <= char_limit:
                return text
            return text[:char_limit]
    
    async def _complete_openai(
        self,
        prompt: str,
        options: LLMOptions,
        model: str
    ) -> LLMResponse:
        """Complete using OpenAI API."""
        client = await self._get_openai_client()
        
        messages = []
        if options.system_prompt:
            messages.append({"role": "system", "content": options.system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        try:
            kwargs = {
                "model": model,
                "messages": messages,
                "max_tokens": options.max_tokens,
                "temperature": options.temperature,
            }
            
            if options.json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            
            if options.stop_sequences:
                kwargs["stop"] = options.stop_sequences
            
            response = await client.chat.completions.create(**kwargs)
            
            choice = response.choices[0]
            usage = response.usage
            
            return LLMResponse(
                content=choice.message.content or "",
                tokens_used=usage.total_tokens if usage else 0,
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                model=model,
                finish_reason=choice.finish_reason or ""
            )
        
        except Exception as e:
            error_str = str(e).lower()
            if "rate" in error_str and "limit" in error_str:
                raise LLMRateLimitError(str(e))
            elif "context" in error_str or "length" in error_str:
                raise LLMContextLengthError(str(e))
            else:
                raise LLMAPIError(str(e))
    
    async def _complete_anthropic(
        self,
        prompt: str,
        options: LLMOptions,
        model: str
    ) -> LLMResponse:
        """Complete using Anthropic API."""
        client = await self._get_anthropic_client()
        
        try:
            kwargs = {
                "model": model,
                "max_tokens": options.max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            
            if options.system_prompt:
                kwargs["system"] = options.system_prompt
            
            if options.stop_sequences:
                kwargs["stop_sequences"] = options.stop_sequences
            
            # Anthropic uses top_p instead of temperature for some control
            # but also supports temperature
            kwargs["temperature"] = options.temperature
            
            response = await client.messages.create(**kwargs)
            
            content = ""
            if response.content and len(response.content) > 0:
                content = response.content[0].text
            
            return LLMResponse(
                content=content,
                tokens_used=response.usage.input_tokens + response.usage.output_tokens,
                prompt_tokens=response.usage.input_tokens,
                completion_tokens=response.usage.output_tokens,
                model=model,
                finish_reason=response.stop_reason or ""
            )
        
        except Exception as e:
            error_str = str(e).lower()
            if "rate" in error_str:
                raise LLMRateLimitError(str(e))
            elif "context" in error_str or "length" in error_str:
                raise LLMContextLengthError(str(e))
            else:
                raise LLMAPIError(str(e))
    
    async def _complete_gemini(
        self,
        prompt: str,
        options: LLMOptions,
        model: str
    ) -> LLMResponse:
        """Complete using Google Gemini API (new google.genai SDK)."""
        client = self._get_gemini_client()
        
        try:
            # Build the full prompt with system instruction if provided
            full_prompt = prompt
            if options.system_prompt:
                full_prompt = f"{options.system_prompt}\n\n{prompt}"
            
            # Use gemini-2.0-flash as default (stable model)
            model_name = "gemini-2.0-flash"
            if model and model != "gemini-1.5-flash":
                model_name = model
            
            # Generate content using new SDK
            response = client.models.generate_content(
                model=model_name,
                contents=full_prompt
            )
            
            # Extract content from response
            content = response.text if response.text else ""
            
            # Get token counts if available
            prompt_tokens = 0
            completion_tokens = 0
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                prompt_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0)
                completion_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0)
            
            return LLMResponse(
                content=content,
                tokens_used=prompt_tokens + completion_tokens,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                model=model_name,
                finish_reason="stop"
            )
        
        except Exception as e:
            error_str = str(e).lower()
            if "rate" in error_str or "quota" in error_str:
                raise LLMRateLimitError(str(e))
            elif "context" in error_str or "length" in error_str or "too long" in error_str:
                raise LLMContextLengthError(str(e))
            else:
                raise LLMAPIError(str(e))
    
    def _validate_json_schema(self, data: dict, schema: dict) -> None:
        """Basic JSON schema validation."""
        # Simple validation - check required fields exist
        if "required" in schema:
            for field in schema["required"]:
                if field not in data:
                    raise LLMError(f"Missing required field: {field}")
        
        if "properties" in schema:
            for field, props in schema["properties"].items():
                if field in data:
                    expected_type = props.get("type")
                    if expected_type:
                        self._validate_type(data[field], expected_type, field)
    
    def _validate_type(self, value, expected_type: str, field: str) -> None:
        """Validate value matches expected JSON type."""
        type_map = {
            "string": str,
            "number": (int, float),
            "integer": int,
            "boolean": bool,
            "array": list,
            "object": dict,
        }
        
        if expected_type in type_map:
            if not isinstance(value, type_map[expected_type]):
                raise LLMError(
                    f"Field '{field}' expected {expected_type}, got {type(value).__name__}"
                )


# =============================================================================
# MOCK CLIENT FOR TESTING
# =============================================================================

class MockLLMClient(LLMClient):
    """Mock LLM client for testing without API calls."""
    
    def __init__(self):
        super().__init__()
        self._responses = []
        self._call_count = 0
    
    def set_responses(self, responses: list[str]):
        """Set mock responses to return."""
        self._responses = responses
    
    async def complete(
        self,
        prompt: str,
        options: Optional[LLMOptions] = None
    ) -> LLMResponse:
        """Return mock response."""
        if self._responses:
            content = self._responses[self._call_count % len(self._responses)]
        else:
            content = f"Mock response for: {prompt[:50]}..."
        
        self._call_count += 1
        
        return LLMResponse(
            content=content,
            tokens_used=100,
            prompt_tokens=50,
            completion_tokens=50,
            model="mock-model",
            finish_reason="stop"
        )


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

llm_client = LLMClient()


"""
OWNER: Shan Truong
"""