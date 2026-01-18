"""
Test Question Answerer
======================

Unit tests for Q&A orchestration in reasoning/question_answerer.py.

Tests the following functionality:
- classify_question(): Question type classification
- calculate_confidence(): Answer confidence scoring
- parse_citations(): Citation extraction from LLM output

Verifies correct question routing and answer formatting.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_question_classification():
    """Test question type classification."""
    from reasoning.question_answerer import question_answerer
    from models.question import QuestionType
    
    # Location questions
    q_type = question_answerer.classify_question("Where is the login function?")
    assert q_type == QuestionType.LOCATION
    
    q_type = question_answerer.classify_question("Find the database connection")
    assert q_type == QuestionType.LOCATION
    print("  ✓ Location question classification")
    
    # Explanation questions
    q_type = question_answerer.classify_question("What does process_data do?")
    assert q_type == QuestionType.EXPLANATION
    
    q_type = question_answerer.classify_question("Explain the auth module")
    assert q_type == QuestionType.EXPLANATION
    print("  ✓ Explanation question classification")
    
    # Flow questions
    q_type = question_answerer.classify_question("What happens when a user logs in?")
    assert q_type == QuestionType.FLOW
    print("  ✓ Flow question classification")
    
    # Comparison questions
    q_type = question_answerer.classify_question("Should I use A or B?")
    assert q_type == QuestionType.COMPARISON
    print("  ✓ Comparison question classification")


def test_confidence_calculation():
    """Test answer confidence scoring."""
    from reasoning.question_answerer import question_answerer
    from models.question import RetrievedChunk, Citation
    
    chunks = [
        RetrievedChunk(
            id="c1", file_id="f1", file_path="test.py",
            content="def test(): pass", start_line=1, end_line=1, score=0.9
        )
    ]
    
    # High confidence answer
    confidence = question_answerer.calculate_confidence(
        "The function is clearly defined in test.py",
        [Citation(file_path="test.py", start_line=1, end_line=1, code_snippet="")],
        chunks
    )
    assert confidence > 0.5
    print(f"  ✓ High confidence: {confidence:.2f}")
    
    # Low confidence answer
    confidence = question_answerer.calculate_confidence(
        "I'm not sure but it might be in test.py",
        [],
        []
    )
    assert confidence < 0.5
    print(f"  ✓ Low confidence: {confidence:.2f}")


def test_citation_parsing():
    """Test citation extraction from LLM output."""
    from reasoning.question_answerer import question_answerer
    from models.question import RetrievedChunk
    
    chunks = [
        RetrievedChunk(
            id="c1", file_id="f1", file_path="auth/login.py",
            content="def login(): pass", start_line=10, end_line=20, score=0.9
        ),
        RetrievedChunk(
            id="c2", file_id="f2", file_path="utils/helpers.py",
            content="def helper(): pass", start_line=1, end_line=5, score=0.8
        ),
    ]
    
    raw_answer = "The login is in [auth/login.py:10] and uses [utils/helpers.py]"
    citations = question_answerer.parse_citations(raw_answer, chunks)
    
    assert len(citations) >= 1
    print(f"  ✓ Citation parsing: {len(citations)} citations extracted")


def run_all():
    """Run all question answerer tests."""
    print("\n[Question Answerer] Running tests...")
    test_question_classification()
    test_confidence_calculation()
    test_citation_parsing()
    print("[Question Answerer] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
