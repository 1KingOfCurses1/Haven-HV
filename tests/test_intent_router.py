"""
Tests for Intent Router
=======================

Unit tests for intent classification and response generation.

Run with: python -m pytest tests/test_intent_router.py -v
"""

import pytest
from reasoning.intent_router import (
    classify_intent, Intent, IntentResult,
    generate_profile_update_response,
    generate_profile_query_response,
    generate_greeting_response
)


class TestIntentClassification:
    """Tests for classify_intent function."""
    
    def test_profile_update_my_name_is(self):
        """Test 'my name is X' pattern."""
        result = classify_intent("my name is Shan")
        assert result.intent == Intent.PROFILE_UPDATE
        assert result.extracted_name == "Shan"
    
    def test_profile_update_call_me(self):
        """Test 'call me X' pattern."""
        result = classify_intent("call me Alex")
        assert result.intent == Intent.PROFILE_UPDATE
        assert result.extracted_name == "Alex"
    
    def test_profile_update_i_am(self):
        """Test 'i am X' pattern."""
        result = classify_intent("I'm John")
        assert result.intent == Intent.PROFILE_UPDATE
        assert result.extracted_name == "John"
    
    def test_profile_update_excludes_errors(self):
        """Test that error messages are NOT classified as profile updates."""
        result = classify_intent("I am running into an error")
        assert result.intent == Intent.REPO_QA
        assert result.extracted_name is None
    
    def test_profile_update_excludes_trying(self):
        """Test that 'I am trying' is NOT a profile update."""
        result = classify_intent("I'm trying to understand this code")
        assert result.intent == Intent.REPO_QA
    
    def test_profile_query_what_is_my_name(self):
        """Test 'what is my name' pattern."""
        result = classify_intent("what is my name")
        assert result.intent == Intent.PROFILE_QUERY
    
    def test_profile_query_do_you_remember(self):
        """Test 'do you remember my name' pattern."""
        result = classify_intent("do you remember my name?")
        assert result.intent == Intent.PROFILE_QUERY
    
    def test_greeting_hi(self):
        """Test simple greeting."""
        result = classify_intent("hi")
        assert result.intent == Intent.GREETING
    
    def test_greeting_hello(self):
        """Test hello greeting."""
        result = classify_intent("Hello!")
        assert result.intent == Intent.GREETING
    
    def test_greeting_with_content_is_qa(self):
        """Test that greeting + content is treated as Q&A."""
        result = classify_intent("Hi, how does authentication work?")
        assert result.intent == Intent.REPO_QA
    
    def test_repo_qa_default(self):
        """Test normal question is classified as REPO_QA."""
        result = classify_intent("How does authentication work?")
        assert result.intent == Intent.REPO_QA
    
    def test_repo_qa_where_question(self):
        """Test location question."""
        result = classify_intent("Where is the main function?")
        assert result.intent == Intent.REPO_QA
    
    def test_length_constraint_in_n_sentences(self):
        """Test 'in N sentences' detection."""
        result = classify_intent("In 3 sentences explain what this does")
        assert result.length_constraint == 3
    
    def test_length_constraint_range(self):
        """Test 'in N-M sentences' detection (uses first number)."""
        result = classify_intent("In 3-5 sentences explain the architecture")
        assert result.length_constraint == 3  # Uses first number of range
    
    def test_length_constraint_one_sentence(self):
        """Test 'one sentence' detection."""
        result = classify_intent("In one sentence, what is this repo?")
        assert result.length_constraint == 1
    
    def test_brevity_tldr(self):
        """Test 'tldr' brevity detection."""
        result = classify_intent("tldr what does this do")
        assert result.brevity_requested == True
    
    def test_brevity_brief(self):
        """Test 'briefly' brevity detection."""
        result = classify_intent("briefly explain the main function")
        assert result.brevity_requested == True


class TestResponseGeneration:
    """Tests for response generation functions."""
    
    def test_profile_update_response(self):
        """Test profile update acknowledgment."""
        response = generate_profile_update_response("Shan")
        assert "Shan" in response
        assert len(response.split('.')) <= 2  # At most 1-2 sentences
    
    def test_profile_query_response_with_name(self):
        """Test profile query with stored name."""
        response = generate_profile_query_response("Shan")
        assert "Shan" in response
        assert len(response.split('.')) <= 2
    
    def test_profile_query_response_without_name(self):
        """Test profile query without stored name."""
        response = generate_profile_query_response(None)
        assert "don't have" in response.lower() or "what should" in response.lower()
    
    def test_greeting_response_with_name(self):
        """Test greeting with stored name."""
        response = generate_greeting_response("Shan")
        assert "Shan" in response
        assert "Hello" in response or "hello" in response
    
    def test_greeting_response_without_name(self):
        """Test greeting without stored name."""
        response = generate_greeting_response(None)
        assert "Hello" in response or "hello" in response


class TestNameExtraction:
    """Tests for name extraction from various patterns."""
    
    def test_title_case_name(self):
        """Test that name is title-cased."""
        result = classify_intent("my name is john")
        assert result.extracted_name == "John"
    
    def test_multi_word_name(self):
        """Test multi-word names."""
        result = classify_intent("my name is John Smith")
        assert result.extracted_name == "John Smith"
    
    def test_name_with_punctuation(self):
        """Test name followed by punctuation."""
        result = classify_intent("My name is Alex!")
        assert result.extracted_name == "Alex"
    
    def test_name_strips_filler_words(self):
        """Test that filler words after name are stripped."""
        result = classify_intent("My name is Alex and I need help")
        assert result.extracted_name == "Alex"


class TestResponseDepth:
    """Tests for response depth classification."""
    
    def test_in_depth_explicit_keyword(self):
        """Test 'in depth' triggers IN_DEPTH."""
        from reasoning.intent_router import ResponseDepth
        result = classify_intent("explain in depth what each file does")
        assert result.response_depth == ResponseDepth.IN_DEPTH
    
    def test_detailed_triggers_in_depth(self):
        """Test 'detailed' triggers IN_DEPTH."""
        from reasoning.intent_router import ResponseDepth
        result = classify_intent("give me a detailed explanation")
        assert result.response_depth == ResponseDepth.IN_DEPTH
    
    def test_walk_me_through_triggers_in_depth(self):
        """Test 'walk me through' triggers IN_DEPTH."""
        from reasoning.intent_router import ResponseDepth
        result = classify_intent("walk me through the authentication flow")
        assert result.response_depth == ResponseDepth.IN_DEPTH
    
    def test_brevity_triggers_brief(self):
        """Test brevity keywords trigger BRIEF."""
        from reasoning.intent_router import ResponseDepth
        result = classify_intent("briefly explain what this does")
        assert result.response_depth == ResponseDepth.BRIEF
    
    def test_simple_question_is_brief(self):
        """Test simple question gets BRIEF."""
        from reasoning.intent_router import ResponseDepth
        result = classify_intent("what language is this project in")
        assert result.response_depth == ResponseDepth.BRIEF
    
    def test_standard_default(self):
        """Test normal question gets STANDARD."""
        from reasoning.intent_router import ResponseDepth
        result = classify_intent("how does authentication work")
        assert result.response_depth == ResponseDepth.STANDARD
    
    def test_complexity_upgrades_to_standard(self):
        """Test complexity indicator upgrades to STANDARD."""
        from reasoning.intent_router import ResponseDepth
        result = classify_intent("explain the architecture")
        assert result.response_depth == ResponseDepth.STANDARD


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
