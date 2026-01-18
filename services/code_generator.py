"""
Code Generator Service
======================

Automated code modification engine leveraging Large Language Models.

This service is responsible for translating abstract refactor plans and
natural language instructions into concrete code changes. It handles
context preparation, LLM prompting for code generation, and result
parsing.

CAPABILITIES:
-------------
1. CONTEXTUAL GENERATION: Injects relevant file contents and dependencies.
2. SYNTAX VALIDATION: (Future) Ensuring generated code matches target language.
3. INCREMENTAL UPDATES: Generating specific patches or full file rewrites.
4. LANGUAGE SUPPORT: Multi-language generation (Python, JS, TS).

PROCESS FLOW:
-------------
1. LOAD CONTEXT: Gather all files identified in the refactor plan.
2. PROMPT CONSTRUCTION: Build instructions with context and constraints.
3. LLM EXECUTION: High-temperature generation for creative problem solving.
4. PARSING: Extracting code blocks from LLM markdown responses.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional
from dataclasses import dataclass

from ai.llm_client import LLMClient, LLMOptions
from core.config import config


@dataclass
class GeneratedCode:
    """Result of code generation."""
    success: bool
    new_content: Optional[str] = None
    error: Optional[str] = None
    explanation: Optional[str] = None


class CodeGenerator:
    """
    Service for generating code changes based on refactor instructions.
    Uses LLM to rewrite file contents.
    """
    
    def __init__(self):
        self.llm = LLMClient()
    
    async def generate_file_changes(
        self,
        file_path: str,
        current_content: str,
        instruction: str,
        context: Optional[str] = None
    ) -> GeneratedCode:
        """
        Generate new file content based on refactor instructions.
        
        Args:
            file_path: Path to the file being modified
            current_content: Current file content
            instruction: What changes to make
            context: Additional context (e.g., related files, plan details)
        
        Returns:
            GeneratedCode with new content or error
        """
        prompt = self._build_prompt(file_path, current_content, instruction, context)
        
        try:
            response = await self.llm.complete(
                prompt=prompt,
                options=LLMOptions(
                    temperature=0.2,
                    max_tokens=8000
                )
            )
            
            # Extract code from response
            new_content = self._extract_code(response.content)
            
            if not new_content:
                return GeneratedCode(
                    success=False,
                    error="Failed to extract code from LLM response"
                )
            
            return GeneratedCode(
                success=True,
                new_content=new_content,
                explanation=self._extract_explanation(response.content)
            )
            
        except Exception as e:
            return GeneratedCode(
                success=False,
                error=str(e)
            )
    
    def _build_prompt(
        self,
        file_path: str,
        current_content: str,
        instruction: str,
        context: Optional[str]
    ) -> str:
        """Build the LLM prompt for code generation."""
        
        prompt = f"""You are an expert software engineer tasked with refactoring code.

## Task
{instruction}

## File to Modify
**Path:** `{file_path}`

## Current Content
```
{current_content}
```
"""
        
        if context:
            prompt += f"""
## Additional Context
{context}
"""
        
        prompt += """
## Instructions
1. Analyze the current code carefully
2. Apply the requested changes while maintaining code style
3. Preserve all existing functionality unless explicitly asked to change it
4. Add comments for complex logic
5. Keep the code clean and readable

## Output Format
First, briefly explain what changes you're making (2-3 sentences).

Then provide the COMPLETE new file content wrapped in a code block:

```
[complete new file content here]
```

IMPORTANT: Output the ENTIRE file content, not just the changed parts. The output will replace the original file completely.
"""
        
        return prompt
    
    def _extract_code(self, response: str) -> Optional[str]:
        """Extract code block from LLM response."""
        import re
        
        # Try to find code block with language specifier
        patterns = [
            r'```(?:python|javascript|typescript|java|go|rust|cpp|c|ruby|php|swift|kotlin)?\n(.*?)```',
            r'```\n(.*?)```',
            r'```(.*?)```',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, response, re.DOTALL)
            if match:
                code = match.group(1).strip()
                if code:
                    return code
        
        return None
    
    def _extract_explanation(self, response: str) -> Optional[str]:
        """Extract explanation before the code block."""
        import re
        
        # Get text before the first code block
        match = re.search(r'^(.*?)```', response, re.DOTALL)
        if match:
            explanation = match.group(1).strip()
            # Clean up common prefixes
            for prefix in ['Here are the changes:', 'Changes:', 'Explanation:']:
                explanation = explanation.replace(prefix, '').strip()
            return explanation if explanation else None
        
        return None


# Singleton instance
_code_generator: Optional[CodeGenerator] = None


def get_code_generator() -> CodeGenerator:
    """Get or create the CodeGenerator singleton."""
    global _code_generator
    if _code_generator is None:
        _code_generator = CodeGenerator()
    return _code_generator
