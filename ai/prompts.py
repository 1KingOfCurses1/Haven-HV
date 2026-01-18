"""
Prompt Templates
================

Contains all prompt templates for LLM interactions.

FUNCTIONALITY:
- Store prompt templates as constants
- Format prompts with variables
- Version control for prompts (easy to iterate)

PROMPT CATEGORIES:
1. QUESTION_ANSWERING - Answer questions about the codebase
2. REFACTOR_PLANNING - Generate refactor plans
3. CODE_EXPLANATION - Explain what code does
4. RISK_ASSESSMENT - Assess risk of changes

USAGE:
    from ai.prompts import QUESTION_PROMPT, format_prompt
    
    prompt = format_prompt(QUESTION_PROMPT, {
        'repo_name': 'my-repo',
        'question': 'Where is auth handled?',
        'context': '...'
    })

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional


# =============================================================================
# QUESTION ANSWERING PROMPTS
# =============================================================================

QUESTION_SYSTEM_PROMPT = """
You are an expert code analyst. You answer questions about codebases with precision 
and always cite specific file locations.

RULES:
1. Only use information from the provided code context
2. Always cite specific files and line numbers using [file_path:line_number] format
3. If you're not sure, say so explicitly
4. Be concise but complete
5. When referencing code, quote the relevant snippet
6. Explain your reasoning
"""

QUESTION_PROMPT = """
Repository: {repo_name}
Languages: {languages}

CODE CONTEXT:
{context}

QUESTION: {question}

Provide your answer in this format:
1. Direct answer to the question
2. Relevant code locations with explanations:
   - [file_path:start_line-end_line] - explanation of why this is relevant
3. Confidence: high/medium/low
4. What you're uncertain about (if anything)
"""

# =============================================================================
# REFACTOR PLANNING PROMPTS
# =============================================================================

REFACTOR_SYSTEM_PROMPT = """
You are a senior software engineer planning a safe, incremental refactor.
Your plans should be actionable, low-risk, and broken into reviewable PRs.

RULES:
1. Always prefer incremental changes over big-bang refactors
2. Consider test coverage and validation at each step
3. Identify risks and unknowns explicitly
4. Each PR should be independently mergeable and not break the build
5. Consider backward compatibility
6. Provide concrete file and function names
"""

REFACTOR_PROMPT = """
Repository: {repo_name}
Refactor Request: {request}

CODE CONTEXT:
{context}

DEPENDENCY INFORMATION:
- Files that import affected code: {dependents}
- Files that affected code imports: {dependencies}
- Blast radius: {blast_radius} files potentially affected

Generate 2-3 refactor options. For each option provide:

## Option Title

**Description**: What this approach does

**Risk Assessment**: 
- Overall Risk Score: X/10
- Blast Radius: X files
- Complexity: low/medium/high
- Test Coverage Risk: low/medium/high

**Affected Files**:
- file_path (change_type): description

**PR Plan**:
1. PR #1: Title - description
   - Files: [list]
2. PR #2: Title - description
   - Files: [list]

**Validation Steps**:
1. Step description
2. Step description

**Assumptions**:
- assumption 1
- assumption 2

**Unknowns**:
- unknown 1
- unknown 2
"""

REFACTOR_ANALYSIS_PROMPT = """
Analyze the following refactor request and identify:
1. What type of refactor is being requested (extract, rename, move, simplify, etc.)
2. What files/modules appear to be targeted
3. The scope (single file, module, or repo-wide)
4. Key terms and concepts mentioned

Request: {request}

Repository Structure:
{repo_structure}

Respond in JSON format:
{{
    "refactor_type": "string",
    "target_files": ["list", "of", "files"],
    "scope": "file|module|repo",
    "keywords": ["list", "of", "keywords"]
}}
"""

# =============================================================================
# CODE EXPLANATION PROMPTS
# =============================================================================

EXPLANATION_SYSTEM_PROMPT = """
You are an expert software engineer explaining code to other developers.
Be clear, technical, and thorough.
"""

EXPLANATION_PROMPT = """
Explain the following code in plain English:

```{language}
{code}
```

File: {file_path}

Explain:
1. What this code does (high level)
2. Key functions/classes and their purposes
3. Important dependencies or side effects
4. Any potential issues or code smells
"""

# =============================================================================
# RISK ASSESSMENT PROMPTS
# =============================================================================

RISK_ASSESSMENT_PROMPT = """
Assess the risk of the following code changes:

CHANGED FILES:
{changed_files}

DEPENDENCY GRAPH INFO:
- Direct dependents: {direct_dependents}
- Transitive dependents: {transitive_dependents}
- Change involves entry points: {involves_entry_points}
- Change involves shared utilities: {involves_shared_utils}

Test Coverage:
{test_coverage_info}

Analyze the risk on a scale of 1-10 for:
1. Blast Radius: How many files could be affected?
2. Complexity: How complex are the changes?
3. Test Coverage Risk: How well-tested is the affected code?
4. High-Risk Patterns: Does this touch security, config, or critical paths?

Provide your assessment in JSON format:
{{
    "overall_score": int,
    "blast_radius_score": int,
    "complexity_score": int,
    "test_coverage_score": int,
    "risk_factors": [
        {{"name": "string", "score": int, "explanation": "string"}}
    ],
    "recommendations": ["string"]
}}
"""

# =============================================================================
# DEPENDENCY ANALYSIS PROMPTS
# =============================================================================

DEPENDENCY_ANALYSIS_PROMPT = """
Analyze the dependencies in this code:

```{language}
{code}
```

File: {file_path}

Identify:
1. What this file imports (internal and external)
2. What functions/classes are exported
3. Potential circular dependency risks
4. Coupling concerns

Respond in JSON format:
{{
    "imports": [
        {{"source": "path", "names": ["list"], "is_external": boolean}}
    ],
    "exports": ["list", "of", "exports"],
    "circular_risks": ["potential", "issues"],
    "coupling_concerns": ["concerns"]
}}
"""

# =============================================================================
# CODE SEARCH / FINDING PROMPTS
# =============================================================================

CODE_SEARCH_PROMPT = """
Based on the question: "{question}"

Identify what code elements we should search for:
1. Function/class names that might be relevant
2. Keywords to search for in the code
3. File patterns that might contain the answer

Respond in JSON format:
{{
    "entity_names": ["function", "or", "class", "names"],
    "keywords": ["search", "terms"],
    "file_patterns": ["*.py", "auth/*"]
}}
"""

# =============================================================================
# ONBOARDING / ARCHITECTURE PROMPTS
# =============================================================================

ARCHITECTURE_SUMMARY_PROMPT = """
Based on the repository structure and code, provide an architecture overview:

Repository: {repo_name}
Primary Languages: {languages}

Structure:
{structure}

Key Entry Points:
{entry_points}

Dependency Overview:
{dependency_summary}

Provide:
1. High-level architecture description
2. Main modules and their purposes
3. Data flow overview
4. Key design patterns used
5. Potential architectural concerns
"""

ONBOARDING_PROMPT = """
Create an onboarding guide for a new developer joining this project:

Repository: {repo_name}
Languages: {languages}
File Count: {file_count}

Key Modules:
{modules}

Entry Points:
{entry_points}

Dependencies:
{dependencies}

Create a structured guide covering:
1. Project Overview
2. Setup Instructions
3. Key Files to Start With
4. Architecture Overview
5. Common Workflows
6. Important Conventions
"""

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def format_prompt(template: str, variables: dict) -> str:
    """
    Formats a prompt template with variables.
    
    Uses Python's str.format() with safe handling of missing keys.
    
    Args:
        template: Prompt template with {variable} placeholders
        variables: Dict of variable names to values
    
    Returns:
        Formatted prompt string
    
    Example:
        prompt = format_prompt(
            "Hello {name}, welcome to {project}",
            {"name": "Alice", "project": "CodeRAG"}
        )
    """
    try:
        # Use format_map with a defaultdict-like behavior
        class SafeDict(dict):
            def __missing__(self, key):
                return f"{{{key}}}"  # Keep placeholder if missing
        
        return template.format_map(SafeDict(variables))
    except (KeyError, ValueError) as e:
        # Fallback: simple replacement
        result = template
        for key, value in variables.items():
            result = result.replace(f"{{{key}}}", str(value))
        return result


def format_context(
    chunks: list,
    max_tokens: int = 4000,
    include_line_numbers: bool = True
) -> str:
    """
    Formats retrieved chunks into context string for prompt.
    Truncates if exceeds max_tokens.
    
    Args:
        chunks: List of RetrievedChunk objects
        max_tokens: Maximum tokens for context
        include_line_numbers: Whether to show line numbers
    
    Returns:
        Formatted context string with file paths and line numbers
    
    Example output:
        [1] File: auth/login.py (lines 10-25)
        ```python
        def authenticate(user, password):
            ...
        ```
    """
    if not chunks:
        return "No relevant code found."
    
    # Rough token estimation (4 chars per token)
    char_limit = max_tokens * 4
    
    context_parts = []
    total_chars = 0
    
    for i, chunk in enumerate(chunks):
        # Get attributes safely
        file_path = getattr(chunk, 'file_path', getattr(chunk, 'path', 'unknown'))
        start_line = getattr(chunk, 'start_line', 0)
        end_line = getattr(chunk, 'end_line', 0)
        content = getattr(chunk, 'content', str(chunk))
        entity_name = getattr(chunk, 'entity_name', None)
        score = getattr(chunk, 'score', 0.0)
        
        # Build header
        header = f"[{i + 1}] File: {file_path}"
        if include_line_numbers and start_line and end_line:
            header += f" (lines {start_line}-{end_line})"
        if entity_name:
            header += f" - {entity_name}"
        if score:
            header += f" [relevance: {score:.2f}]"
        
        # Determine language for syntax highlighting
        language = _detect_language(file_path)
        
        part = f"{header}\n```{language}\n{content}\n```"
        
        # Check if we're over the limit
        if total_chars + len(part) > char_limit:
            # Truncate content if needed
            remaining = char_limit - total_chars - len(header) - 20
            if remaining > 100:
                truncated_content = content[:remaining] + "\n... (truncated)"
                part = f"{header}\n```{language}\n{truncated_content}\n```"
                context_parts.append(part)
            break
        
        context_parts.append(part)
        total_chars += len(part)
    
    return "\n\n".join(context_parts)


def format_file_list(files: list, max_items: int = 20) -> str:
    """
    Formats a list of file paths for display in prompts.
    
    Args:
        files: List of file paths or AffectedFile objects
        max_items: Maximum items to show
    
    Returns:
        Formatted string
    """
    if not files:
        return "None"
    
    lines = []
    for i, f in enumerate(files[:max_items]):
        if hasattr(f, 'file_path'):
            path = f.file_path
            change_type = getattr(f, 'change_type', None)
            if change_type:
                lines.append(f"- {path} ({change_type.value})")
            else:
                lines.append(f"- {path}")
        else:
            lines.append(f"- {f}")
    
    if len(files) > max_items:
        lines.append(f"- ... and {len(files) - max_items} more files")
    
    return "\n".join(lines)


def format_dependency_info(
    dependents: list,
    dependencies: list
) -> tuple[str, str]:
    """
    Formats dependency information for prompts.
    
    Args:
        dependents: Files that import the target
        dependencies: Files that the target imports
    
    Returns:
        Tuple of (dependents_str, dependencies_str)
    """
    dependents_str = format_file_list(dependents) if dependents else "None"
    dependencies_str = format_file_list(dependencies) if dependencies else "None"
    
    return dependents_str, dependencies_str


def _detect_language(file_path: str) -> str:
    """
    Detects programming language from file extension.
    
    Args:
        file_path: Path to the file
    
    Returns:
        Language identifier for syntax highlighting
    """
    extension_map = {
        '.py': 'python',
        '.js': 'javascript',
        '.ts': 'typescript',
        '.jsx': 'jsx',
        '.tsx': 'tsx',
        '.java': 'java',
        '.go': 'go',
        '.rs': 'rust',
        '.c': 'c',
        '.cpp': 'cpp',
        '.h': 'c',
        '.hpp': 'cpp',
        '.rb': 'ruby',
        '.php': 'php',
        '.swift': 'swift',
        '.kt': 'kotlin',
        '.scala': 'scala',
        '.cs': 'csharp',
        '.sh': 'bash',
        '.sql': 'sql',
        '.yaml': 'yaml',
        '.yml': 'yaml',
        '.json': 'json',
        '.xml': 'xml',
        '.html': 'html',
        '.css': 'css',
        '.scss': 'scss',
        '.md': 'markdown',
    }
    
    for ext, lang in extension_map.items():
        if file_path.endswith(ext):
            return lang
    
    return ''  # No syntax highlighting


def build_system_prompt(base_prompt: str, additions: list[str] = None) -> str:
    """
    Builds a system prompt with optional additions.
    
    Args:
        base_prompt: The base system prompt
        additions: Additional instructions to append
    
    Returns:
        Complete system prompt
    """
    if not additions:
        return base_prompt.strip()
    
    return base_prompt.strip() + "\n\n" + "\n".join(additions)


# Version tracking for prompt iteration
PROMPT_VERSION = "1.0.0"


"""
OWNER: Shan Truong
"""