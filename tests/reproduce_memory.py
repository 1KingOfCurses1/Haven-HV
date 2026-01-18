
import asyncio
import sys
import os
from unittest.mock import MagicMock

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.question import Question, Answer, QuestionType
from models.question import RetrievedChunk

async def test_memory_in_prompt():
    print("TEST: Verifying memory is included in prompt...")
    
    from reasoning.question_answerer import QuestionAnswerer
    
    # Mock LLM Client
    qa = QuestionAnswerer()
    qa._llm_client = MagicMock()
    qa._llm_client.complete = MagicMock()
    
    # Mock return value
    mock_response = MagicMock()
    mock_response.content = "I remember you said your name is User."
    qa._llm_client.complete.return_value = mock_response
    
    # Create fake history
    history = [
        Question(
            repo_id="test", 
            text="My name is User", 
            answer=Answer(question_id="old_q", text="Hello User", citations=[], confidence=1.0)
        )
    ]
    
    # Call generate_answer
    await qa.generate_answer(
        question="What is my name?",
        chunks=[],  # No context needed for this test
        repo_metadata={"repo_id": "test"},
        history=history
    )
    
    # Check if prompt contained history
    call_args = qa._llm_client.complete.call_args
    prompt_sent = call_args[0][0]
    
    if "My name is User" in prompt_sent and "Hello User" in prompt_sent:
        print("✅ SUCCESS: History found in prompt.")
    else:
        print("❌ FAILURE: History NOT found in prompt.")
        print(f"Prompt content:\n{prompt_sent}")

if __name__ == "__main__":
    asyncio.run(test_memory_in_prompt())
