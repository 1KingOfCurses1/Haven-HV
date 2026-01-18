"""
Test Question Models
====================

Unit tests for Q&A data structures in models/question.py.

Tests the following classes:
- QuestionType: Enum for question classification
- Citation: Source code reference in an answer
- Answer: LLM-generated response with citations
- Question: User query about the codebase
- RetrievedChunk: Code chunk from similarity search

All tests verify model creation, defaults, and property access.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_question_types():
    """Test QuestionType enum values."""
    from models.question import QuestionType
    
    assert QuestionType.LOCATION.value == "location"
    assert QuestionType.EXPLANATION.value == "explanation"
    assert QuestionType.FLOW.value == "flow"
    assert QuestionType.COMPARISON.value == "comparison"
    assert QuestionType.GENERAL.value == "general"
    print("  ✓ QuestionType enum values")


def test_citation():
    """Test Citation model creation."""
    from models.question import Citation
    
    citation = Citation(
        file_path="auth/login.py",
        start_line=10,
        end_line=25,
        code_snippet="def authenticate(user, password):",
        explanation="Authentication function",
        relevance_score=0.95
    )
    assert citation.file_path == "auth/login.py"
    assert citation.relevance_score == 0.95
    print("  ✓ Citation creation")


def test_answer():
    """Test Answer model creation with citations."""
    from models.question import Answer, Citation
    
    answer = Answer(
        question_id="q1",
        text="The authentication is handled in auth/login.py",
        citations=[Citation(
            file_path="auth/login.py",
            start_line=1,
            end_line=10,
            code_snippet="def login():"
        )],
        confidence=0.85
    )
    assert len(answer.citations) == 1
    assert answer.confidence == 0.85
    print("  ✓ Answer creation with citations")


def test_question():
    """Test Question model creation."""
    from models.question import Question, QuestionType
    
    question = Question(
        repo_id="repo1",
        text="Where is authentication handled?",
        type=QuestionType.LOCATION
    )
    assert question.type == QuestionType.LOCATION
    assert question.answer is None
    print("  ✓ Question creation")


def test_retrieved_chunk():
    """Test RetrievedChunk model creation."""
    from models.question import RetrievedChunk
    
    chunk = RetrievedChunk(
        id="c1",
        file_id="f1",
        file_path="utils/helpers.py",
        content="def helper(): pass",
        start_line=1,
        end_line=1,
        score=0.92,
        entity_name="helper"
    )
    assert chunk.score == 0.92
    assert chunk.entity_name == "helper"
    print("  ✓ RetrievedChunk creation")


def run_all():
    """Run all question model tests."""
    print("\n[Question Models] Running tests...")
    test_question_types()
    test_citation()
    test_answer()
    test_question()
    test_retrieved_chunk()
    print("[Question Models] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
