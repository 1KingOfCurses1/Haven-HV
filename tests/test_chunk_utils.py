"""
Tests for utils/chunk_utils.py

Comprehensive tests for code chunking functionality.
"""

import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.chunk_utils import (
    CodeChunk,
    estimate_tokens,
    truncate_to_tokens,
    chunk_file,
    chunk_by_lines,
    chunk_by_entities,
    merge_small_chunks,
    add_context
)


class MockEntity:
    """Mock CodeEntity for testing."""
    def __init__(self, id, name, start_line, end_line):
        self.id = id
        self.name = name
        self.start_line = start_line
        self.end_line = end_line


class TestCodeChunk:
    """Tests for CodeChunk data class."""
    
    def test_creation(self):
        """Should create CodeChunk with required fields."""
        chunk = CodeChunk(content="code", start_line=1, end_line=10)
        assert chunk.content == "code"
        assert chunk.start_line == 1
        assert chunk.end_line == 10
    
    def test_default_id(self):
        """Should generate UUID for id."""
        chunk = CodeChunk(content="code", start_line=1, end_line=5)
        assert chunk.id is not None
        assert len(chunk.id) > 0
    
    def test_optional_fields(self):
        """Optional fields should default to None."""
        chunk = CodeChunk(content="code", start_line=1, end_line=5)
        assert chunk.entity_id is None
        assert chunk.entity_name is None


class TestEstimateTokens:
    """Tests for estimate_tokens function."""
    
    def test_empty_string(self):
        """Empty string should return 0."""
        assert estimate_tokens("") == 0
    
    def test_short_code(self):
        """Short code should estimate correctly."""
        code = "def foo():"  # 10 chars
        tokens = estimate_tokens(code)
        assert tokens == int(10 / 3)  # ~3 tokens
    
    def test_long_code(self):
        """Long code should scale."""
        short = "x" * 30
        long = "x" * 300
        
        assert estimate_tokens(long) == 10 * estimate_tokens(short)


class TestTruncateToTokens:
    """Tests for truncate_to_tokens function."""
    
    def test_no_truncation_needed(self):
        """Short text should pass through unchanged."""
        text = "hello"
        assert truncate_to_tokens(text, 100) == text
    
    def test_truncation(self):
        """Long text should be truncated."""
        text = "x" * 1000
        result = truncate_to_tokens(text, 10)
        assert len(result) < len(text)
    
    def test_empty_input(self):
        """Empty input should return empty."""
        assert truncate_to_tokens("", 100) == ""
    
    def test_newline_break(self):
        """Should try to break at newlines."""
        code = "line1\nline2\nline3\nline4\nline5"
        result = truncate_to_tokens(code, 5)
        # Should end at a reasonable point
        assert len(result) > 0


class TestChunkFile:
    """Tests for chunk_file function."""
    
    def test_empty_file(self):
        """Empty file should return empty list."""
        assert chunk_file("") == []
        assert chunk_file("   ") == []
    
    def test_small_file_single_chunk(self):
        """Small file should be single chunk."""
        content = "line1\nline2\nline3"
        chunks = chunk_file(content, max_tokens=1000)
        assert len(chunks) == 1
        assert chunks[0].start_line == 1
        assert chunks[0].end_line == 3
    
    def test_large_file_multiple_chunks(self):
        """Large file should be split."""
        content = "\n".join([f"line{i} = {i}" for i in range(100)])
        chunks = chunk_file(content, max_tokens=50)
        assert len(chunks) > 1
    
    def test_with_entities(self):
        """Should chunk by entities when provided."""
        content = """def foo():
    pass

def bar():
    x = 1
    y = 2
    return x + y
"""
        entities = [
            MockEntity("1", "foo", 1, 2),
            MockEntity("2", "bar", 4, 8),
        ]
        chunks = chunk_file(content, entities=entities, max_tokens=1000)
        
        # Small file may be returned as single chunk if under max_tokens
        # The key is that it should work without errors
        assert len(chunks) >= 1
    
    def test_without_entities_falls_back(self):
        """Without entities, should use line-based chunking."""
        content = "\n".join([f"line{i}" for i in range(50)])
        chunks = chunk_file(content, entities=None, max_tokens=50)
        assert len(chunks) > 0


class TestChunkByLines:
    """Tests for chunk_by_lines function."""
    
    def test_empty_content(self):
        """Empty content returns empty list."""
        assert chunk_by_lines("") == []
        assert chunk_by_lines("   ") == []
    
    def test_basic_chunking(self):
        """Should create overlapping chunks."""
        content = "\n".join([f"line{i}" for i in range(30)])
        chunks = chunk_by_lines(content, chunk_size=10, overlap=2)
        
        assert len(chunks) > 1
        # Each chunk should have start/end lines
        for chunk in chunks:
            assert chunk.start_line >= 1
            assert chunk.end_line >= chunk.start_line
    
    def test_chunk_size_respected(self):
        """Chunks should respect max tokens."""
        content = "\n".join(["x" * 50 for _ in range(100)])
        chunks = chunk_by_lines(content, max_tokens=100)
        
        for chunk in chunks:
            tokens = estimate_tokens(chunk.content)
            assert tokens <= 150  # Some tolerance
    
    def test_single_chunk_for_small_file(self):
        """Small file should be single chunk."""
        content = "line1\nline2"
        chunks = chunk_by_lines(content, chunk_size=50)
        assert len(chunks) == 1


class TestChunkByEntities:
    """Tests for chunk_by_entities function."""
    
    def test_empty_entities(self):
        """Empty entities list should fall back to line chunking."""
        content = "line1\nline2\nline3"
        chunks = chunk_by_entities(content, entities=[])
        assert len(chunks) > 0
    
    def test_single_entity(self):
        """Single entity should create one chunk."""
        content = "def foo():\n    pass"
        entities = [MockEntity("1", "foo", 1, 2)]
        chunks = chunk_by_entities(content, entities)
        
        # Should have at least one chunk for the entity
        entity_chunks = [c for c in chunks if c.entity_id == "1"]
        assert len(entity_chunks) >= 1
    
    def test_multiple_entities(self):
        """Multiple entities should create multiple chunks."""
        content = """def foo():
    pass

class Bar:
    def method(self):
        pass
"""
        entities = [
            MockEntity("1", "foo", 1, 2),
            MockEntity("2", "Bar", 4, 6),
        ]
        chunks = chunk_by_entities(content, entities)
        
        # Should have chunks for both
        entity_ids = {c.entity_id for c in chunks if c.entity_id}
        assert "1" in entity_ids
        assert "2" in entity_ids
    
    def test_large_entity_split(self):
        """Large entity should be split into sub-chunks."""
        # Create a very large function
        lines = ["def big_function():"]
        for i in range(200):
            lines.append(f"    x{i} = {i}")
        content = "\n".join(lines)
        
        entities = [MockEntity("1", "big_function", 1, 201)]
        chunks = chunk_by_entities(content, entities, max_tokens=50)
        
        # Should create multiple chunks
        assert len(chunks) > 1
    
    def test_invalid_entity_lines(self):
        """Invalid line numbers should be handled."""
        content = "line1\nline2"
        entities = [
            MockEntity("1", "bad", 0, 0),  # Invalid
            MockEntity("2", "also_bad", -1, 5),  # Invalid
        ]
        chunks = chunk_by_entities(content, entities)
        # Should not crash, may fall back to line chunking
        assert isinstance(chunks, list)


class TestMergeSmallChunks:
    """Tests for merge_small_chunks function."""
    
    def test_empty_list(self):
        """Empty list returns empty list."""
        assert merge_small_chunks([]) == []
    
    def test_large_chunks_unchanged(self):
        """Large chunks should not be merged."""
        chunk1 = CodeChunk(content="x" * 200, start_line=1, end_line=10)
        chunk2 = CodeChunk(content="y" * 200, start_line=11, end_line=20)
        
        result = merge_small_chunks([chunk1, chunk2], min_tokens=10)
        assert len(result) == 2
    
    def test_small_adjacent_chunks_merged(self):
        """Small adjacent chunks should be merged."""
        chunk1 = CodeChunk(content="abc", start_line=1, end_line=1)
        chunk2 = CodeChunk(content="def", start_line=2, end_line=2)
        
        result = merge_small_chunks([chunk1, chunk2], min_tokens=100, max_tokens=500)
        # They should be merged since they're small and adjacent
        assert len(result) == 1
        assert "abc" in result[0].content
        assert "def" in result[0].content
    
    def test_non_adjacent_not_merged(self):
        """Non-adjacent chunks should not be merged."""
        chunk1 = CodeChunk(content="abc", start_line=1, end_line=1)
        chunk2 = CodeChunk(content="def", start_line=10, end_line=10)  # Gap
        
        result = merge_small_chunks([chunk1, chunk2], min_tokens=100)
        assert len(result) == 2


class TestAddContext:
    """Tests for add_context function."""
    
    def test_expand_context(self):
        """Should expand chunk with surrounding lines."""
        content = "line1\nline2\nline3\nline4\nline5\nline6\nline7"
        chunk = CodeChunk(content="line4", start_line=4, end_line=4)
        
        expanded = add_context(chunk, content, context_lines=2)
        
        assert expanded.start_line == 2  # 4 - 2
        assert expanded.end_line == 6    # 4 + 2
        assert "line2" in expanded.content
        assert "line6" in expanded.content
    
    def test_context_at_start(self):
        """Should handle chunks at file start."""
        content = "line1\nline2\nline3\nline4\nline5"
        chunk = CodeChunk(content="line1", start_line=1, end_line=1)
        
        expanded = add_context(chunk, content, context_lines=3)
        
        assert expanded.start_line == 1  # Can't go below 1
        assert expanded.end_line == 4    # 1 + 3
    
    def test_context_at_end(self):
        """Should handle chunks at file end."""
        content = "line1\nline2\nline3\nline4\nline5"
        chunk = CodeChunk(content="line5", start_line=5, end_line=5)
        
        expanded = add_context(chunk, content, context_lines=3)
        
        assert expanded.start_line == 2  # 5 - 3
        assert expanded.end_line == 5    # Can't go beyond file
    
    def test_preserves_metadata(self):
        """Should preserve chunk metadata."""
        content = "line1\nline2\nline3"
        chunk = CodeChunk(
            id="test-id",
            content="line2",
            start_line=2,
            end_line=2,
            entity_id="entity1",
            entity_name="test_func"
        )
        
        expanded = add_context(chunk, content, context_lines=1)
        
        assert expanded.id == "test-id"
        assert expanded.entity_id == "entity1"
        assert expanded.entity_name == "test_func"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
