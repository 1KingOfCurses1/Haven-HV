"""
Tests for ai/prompts.py

Comprehensive tests for prompt templates and formatting.
"""

import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.prompts import (
    QUESTION_SYSTEM_PROMPT, QUESTION_PROMPT,
    REFACTOR_SYSTEM_PROMPT, REFACTOR_PROMPT,
    EXPLANATION_PROMPT,
    format_prompt, format_context, format_file_list,
    format_dependency_info, build_system_prompt,
    _detect_language
)


class MockChunk:
    """Mock chunk for testing."""
    def __init__(self, file_path, content, start_line=1, end_line=10, 
                 score=0.8, entity_name=None):
        self.file_path = file_path
        self.content = content
        self.start_line = start_line
        self.end_line = end_line
        self.score = score
        self.entity_name = entity_name


class MockAffectedFile:
    """Mock affected file for testing."""
    def __init__(self, file_path, change_type=None):
        self.file_path = file_path
        self.change_type = change_type


class MockChangeType:
    """Mock change type enum."""
    def __init__(self, value):
        self.value = value


class TestFormatPrompt:
    """Tests for format_prompt function."""
    
    def test_basic_substitution(self):
        """Should substitute variables correctly."""
        template = "Hello {name}, welcome to {project}"
        result = format_prompt(template, {"name": "Alice", "project": "CodeRAG"})
        assert result == "Hello Alice, welcome to CodeRAG"
    
    def test_missing_variable(self):
        """Should preserve placeholder for missing variables."""
        template = "Hello {name}, your role is {role}"
        result = format_prompt(template, {"name": "Alice"})
        assert "Alice" in result
        assert "{role}" in result
    
    def test_empty_variables(self):
        """Should handle empty variable dict."""
        template = "Hello {name}"
        result = format_prompt(template, {})
        assert "{name}" in result
    
    def test_empty_template(self):
        """Should handle empty template."""
        result = format_prompt("", {"name": "Test"})
        assert result == ""
    
    def test_no_placeholders(self):
        """Should handle template with no placeholders."""
        template = "Hello world"
        result = format_prompt(template, {"name": "Alice"})
        assert result == "Hello world"
    
    def test_special_characters_in_values(self):
        """Should handle special characters in values."""
        template = "Code: {code}"
        result = format_prompt(template, {"code": "def foo(): {return 1}"})
        assert "def foo():" in result
    
    def test_multiline_template(self):
        """Should handle multiline templates."""
        template = """Line 1: {v1}
Line 2: {v2}
Line 3: {v3}"""
        result = format_prompt(template, {"v1": "A", "v2": "B", "v3": "C"})
        assert "Line 1: A" in result
        assert "Line 2: B" in result
        assert "Line 3: C" in result


class TestFormatContext:
    """Tests for format_context function."""
    
    def test_empty_chunks(self):
        """Should handle empty chunks list."""
        result = format_context([])
        assert "No relevant code found" in result
    
    def test_single_chunk(self):
        """Should format single chunk correctly."""
        chunk = MockChunk(
            file_path="test.py",
            content="def hello(): pass",
            start_line=1,
            end_line=1
        )
        result = format_context([chunk])
        
        assert "[1]" in result
        assert "test.py" in result
        assert "def hello():" in result
    
    def test_multiple_chunks(self):
        """Should format multiple chunks with numbering."""
        chunks = [
            MockChunk("a.py", "code_a", 1, 5),
            MockChunk("b.py", "code_b", 10, 20),
        ]
        result = format_context(chunks)
        
        assert "[1]" in result
        assert "[2]" in result
        assert "a.py" in result
        assert "b.py" in result
    
    def test_line_numbers_included(self):
        """Should include line numbers."""
        chunk = MockChunk("test.py", "code", start_line=10, end_line=20)
        result = format_context([chunk], include_line_numbers=True)
        
        assert "10" in result
        assert "20" in result
    
    def test_line_numbers_excluded(self):
        """Should exclude line numbers when disabled."""
        chunk = MockChunk("test.py", "code", start_line=10, end_line=20)
        result = format_context([chunk], include_line_numbers=False)
        
        # Shouldn't have the line range format
        assert "(lines 10-20)" not in result
    
    def test_entity_name_included(self):
        """Should include entity name when present."""
        chunk = MockChunk("test.py", "code", entity_name="my_function")
        result = format_context([chunk])
        
        assert "my_function" in result
    
    def test_relevance_score_included(self):
        """Should include relevance score."""
        chunk = MockChunk("test.py", "code", score=0.95)
        result = format_context([chunk])
        
        assert "0.95" in result
    
    def test_truncation_on_max_tokens(self):
        """Should truncate when exceeding max tokens."""
        # Create chunks that would exceed limit
        chunks = [
            MockChunk("a.py", "x" * 1000, 1, 100),
            MockChunk("b.py", "y" * 1000, 1, 100),
            MockChunk("c.py", "z" * 1000, 1, 100),
        ]
        result = format_context(chunks, max_tokens=500)
        
        # Should be limited
        assert len(result) < 4000
    
    def test_syntax_highlighting_hint(self):
        """Should add language hint for syntax highlighting."""
        chunk = MockChunk("test.py", "def foo(): pass")
        result = format_context([chunk])
        
        assert "```python" in result


class TestFormatFileList:
    """Tests for format_file_list function."""
    
    def test_empty_list(self):
        """Should return 'None' for empty list."""
        assert format_file_list([]) == "None"
    
    def test_simple_paths(self):
        """Should format simple path strings."""
        files = ["a.py", "b.py", "c.py"]
        result = format_file_list(files)
        
        assert "- a.py" in result
        assert "- b.py" in result
        assert "- c.py" in result
    
    def test_affected_file_objects(self):
        """Should format AffectedFile objects."""
        files = [
            MockAffectedFile("a.py", MockChangeType("modify")),
            MockAffectedFile("b.py", MockChangeType("create")),
        ]
        result = format_file_list(files)
        
        assert "a.py" in result
        assert "modify" in result
        assert "b.py" in result
        assert "create" in result
    
    def test_max_items_limit(self):
        """Should limit number of items shown."""
        files = [f"file{i}.py" for i in range(30)]
        result = format_file_list(files, max_items=5)
        
        # Should have 5 listed plus "... more" message
        assert "file0.py" in result
        assert "file4.py" in result
        assert "25 more" in result  # 30 - 5 = 25
    
    def test_at_limit_no_more_message(self):
        """Should not show 'more' message when at limit."""
        files = [f"file{i}.py" for i in range(5)]
        result = format_file_list(files, max_items=5)
        
        assert "more" not in result


class TestFormatDependencyInfo:
    """Tests for format_dependency_info function."""
    
    def test_both_empty(self):
        """Should handle empty lists."""
        deps, dep_by = format_dependency_info([], [])
        assert deps == "None"
        assert dep_by == "None"
    
    def test_with_dependents(self):
        """Should format dependents correctly."""
        deps, dep_by = format_dependency_info(["a.py", "b.py"], [])
        assert "a.py" in deps
        assert "b.py" in deps
    
    def test_with_dependencies(self):
        """Should format dependencies correctly."""
        deps, dep_by = format_dependency_info([], ["utils.py"])
        assert "utils.py" in dep_by


class TestDetectLanguage:
    """Tests for _detect_language internal function."""
    
    def test_python_files(self):
        """Should detect Python files."""
        assert _detect_language("test.py") == "python"
        assert _detect_language("path/to/module.py") == "python"
    
    def test_javascript_files(self):
        """Should detect JavaScript files."""
        assert _detect_language("app.js") == "javascript"
        assert _detect_language("component.jsx") == "jsx"
    
    def test_typescript_files(self):
        """Should detect TypeScript files."""
        assert _detect_language("app.ts") == "typescript"
        assert _detect_language("component.tsx") == "tsx"
    
    def test_other_languages(self):
        """Should detect various languages."""
        assert _detect_language("Main.java") == "java"
        assert _detect_language("main.go") == "go"
        assert _detect_language("lib.rs") == "rust"
        assert _detect_language("code.cpp") == "cpp"
    
    def test_config_files(self):
        """Should detect config file types."""
        assert _detect_language("config.json") == "json"
        assert _detect_language("config.yaml") == "yaml"
        assert _detect_language("config.yml") == "yaml"
    
    def test_unknown_extension(self):
        """Should return empty string for unknown."""
        assert _detect_language("file.xyz") == ""
        assert _detect_language("noextension") == ""


class TestBuildSystemPrompt:
    """Tests for build_system_prompt function."""
    
    def test_base_prompt_only(self):
        """Should return trimmed base prompt."""
        result = build_system_prompt("  Base prompt  ")
        assert result == "Base prompt"
    
    def test_with_additions(self):
        """Should append additions."""
        base = "Base prompt"
        additions = ["Rule 1", "Rule 2"]
        result = build_system_prompt(base, additions)
        
        assert "Base prompt" in result
        assert "Rule 1" in result
        assert "Rule 2" in result
    
    def test_empty_additions(self):
        """Should handle empty additions list."""
        result = build_system_prompt("Base", [])
        assert result == "Base"
    
    def test_none_additions(self):
        """Should handle None additions."""
        result = build_system_prompt("Base", None)
        assert result == "Base"


class TestPromptTemplates:
    """Tests for prompt template constants."""
    
    def test_question_prompt_placeholders(self):
        """Question prompt should have expected placeholders."""
        assert "{repo_name}" in QUESTION_PROMPT
        assert "{languages}" in QUESTION_PROMPT
        assert "{context}" in QUESTION_PROMPT
        assert "{question}" in QUESTION_PROMPT
    
    def test_refactor_prompt_placeholders(self):
        """Refactor prompt should have expected placeholders."""
        assert "{repo_name}" in REFACTOR_PROMPT
        assert "{request}" in REFACTOR_PROMPT
        assert "{context}" in REFACTOR_PROMPT
        assert "{dependents}" in REFACTOR_PROMPT
        assert "{dependencies}" in REFACTOR_PROMPT
        assert "{blast_radius}" in REFACTOR_PROMPT
    
    def test_explanation_prompt_placeholders(self):
        """Explanation prompt should have expected placeholders."""
        assert "{language}" in EXPLANATION_PROMPT
        assert "{code}" in EXPLANATION_PROMPT
        assert "{file_path}" in EXPLANATION_PROMPT
    
    def test_system_prompts_not_empty(self):
        """System prompts should have content."""
        assert len(QUESTION_SYSTEM_PROMPT.strip()) > 50
        assert len(REFACTOR_SYSTEM_PROMPT.strip()) > 50


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
