"""
Question & Answer Routes
========================

API endpoints for asking questions about the codebase.

This module provides the REST API for the Q&A functionality:
- Ask questions about repository code
- Get question history
- Retrieve specific Q&A pairs

The Q&A system uses RAG (Retrieval Augmented Generation):
1. Embed the question
2. Search for relevant code via vector similarity
3. Send context + question to LLM
4. Return answer with citations

ENDPOINTS:
    POST /repos/{id}/questions      - Ask a question
    GET  /repos/{id}/questions      - Get question history
    GET  /repos/{id}/questions/{qid} - Get specific question

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from api.security import limiter, InputSanitizer

# FIXED: Don't use path params in router prefix - FastAPI doesn't support it
router = APIRouter(tags=["questions"])


# =============================================================================
# Request/Response Models
# =============================================================================

class AskQuestionRequest(BaseModel):
    """Request to ask a question."""
    question: str = Field(..., description="Question about the codebase", min_length=3)
    use_full_context: bool = Field(
        default=False, 
        description="Use Gemini 1.5 Pro long-context mode (fits entire repo in context)"
    )


class CitationResponse(BaseModel):
    """Code citation in an answer."""
    file_path: str
    start_line: int
    end_line: int
    code_snippet: str
    explanation: str
    relevance_score: float


class AnswerResponse(BaseModel):
    """Answer response with citations."""
    id: str
    question_id: str
    text: str
    citations: list[CitationResponse]
    confidence: float
    generated_at: str


class QuestionResponse(BaseModel):
    """Question with optional answer."""
    id: str
    repo_id: str
    question: str
    type: str
    asked_at: str
    answer: Optional[AnswerResponse] = None


class QuestionListResponse(BaseModel):
    """List of questions."""
    questions: list[QuestionResponse]
    total: int


# =============================================================================
# Endpoints
# =============================================================================

@router.post("/repos/{repo_id}/questions")
@limiter.limit("30/minute")
async def ask_question(
    request: Request,
    repo_id: str,
    ask_request: AskQuestionRequest
) -> AnswerResponse:
    """
    Ask a question about the repository.
    
    The system will:
    1. Search for relevant code using vector similarity
    2. Send context + question to the LLM
    3. Parse and format citations
    4. Return answer with source references
    
    Example questions:
    - "Where is authentication handled?"
    - "How does the payment processing work?"
    - "What does the UserService class do?"
    """
    from core.orchestrator import orchestrator
    
    mode = "full_context" if ask_request.use_full_context else "rag"
    print(f"[Q&A] Received question for repo {repo_id} (mode={mode}): {ask_request.question[:50]}...")
    
    # Sanitize input
    sanitized_question = InputSanitizer.sanitize_question(ask_request.question)
    
    try:
        if ask_request.use_full_context:
            # Use Gemini 1.5 Pro long-context mode (fits entire repo in context)
            print(f"[Q&A] Using full-context mode with Gemini 1.5 Pro...")
            from reasoning.question_answerer import question_answerer
            answer = await question_answerer.answer_with_full_context(repo_id, sanitized_question)
        else:
            # Use standard RAG mode
            print(f"[Q&A] Calling orchestrator.answer_question (RAG mode)...")
            answer = await orchestrator.answer_question(repo_id, sanitized_question)
        print(f"[Q&A] Got answer: {answer.text[:100]}...")
    except ValueError as e:
        print(f"[Q&A] ValueError: {e}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        import traceback
        print(f"[Q&A] ERROR: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error answering question: {e}")
    
    return AnswerResponse(
        id=answer.id,
        question_id=answer.question_id,
        text=answer.text,
        citations=[
            CitationResponse(
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                code_snippet=c.code_snippet,
                explanation=c.explanation,
                relevance_score=c.relevance_score
            )
            for c in answer.citations
        ],
        confidence=answer.confidence,
        generated_at=answer.generated_at.isoformat()
    )


@router.get("/repos/{repo_id}/questions")
async def get_question_history(
    repo_id: str,
    limit: int = 50,
    offset: int = 0
) -> QuestionListResponse:
    """
    Get question history for a repository.
    
    Returns questions in reverse chronological order (newest first).
    """
    from core.orchestrator import orchestrator
    
    # Verify repo exists
    repo = await orchestrator.get_repository(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    questions = await orchestrator.get_question_history(repo_id, limit, offset)
    
    response_questions = []
    for q in questions:
        answer_response = None
        if q.answer:
            answer_response = AnswerResponse(
                id=q.answer.id,
                question_id=q.answer.question_id,
                text=q.answer.text,
                citations=[
                    CitationResponse(
                        file_path=c.file_path,
                        start_line=c.start_line,
                        end_line=c.end_line,
                        code_snippet=c.code_snippet,
                        explanation=c.explanation,
                        relevance_score=c.relevance_score
                    )
                    for c in q.answer.citations
                ],
                confidence=q.answer.confidence,
                generated_at=q.answer.generated_at.isoformat()
            )
        
        response_questions.append(QuestionResponse(
            id=q.id,
            repo_id=q.repo_id,
            question=q.text,
            type=q.type.value if hasattr(q.type, 'value') else q.type,
            asked_at=q.asked_at.isoformat(),
            answer=answer_response
        ))
    
    return QuestionListResponse(
        questions=response_questions,
        total=len(questions)
    )


@router.get("/repos/{repo_id}/questions/{question_id}")
async def get_question(
    repo_id: str,
    question_id: str
) -> QuestionResponse:
    """Get a specific question and its answer."""
    from storage.question_store import question_store
    from core.orchestrator import orchestrator
    
    # Verify repo exists
    repo = await orchestrator.get_repository(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    question = await question_store.get_question(question_id)
    if not question or question.repo_id != repo_id:
        raise HTTPException(status_code=404, detail="Question not found")
    
    answer_response = None
    if question.answer:
        answer_response = AnswerResponse(
            id=question.answer.id,
            question_id=question.answer.question_id,
            text=question.answer.text,
            citations=[
                CitationResponse(
                    file_path=c.file_path,
                    start_line=c.start_line,
                    end_line=c.end_line,
                    code_snippet=c.code_snippet,
                    explanation=c.explanation,
                    relevance_score=c.relevance_score
                )
                for c in question.answer.citations
            ],
            confidence=question.answer.confidence,
            generated_at=question.answer.generated_at.isoformat()
        )
    
    return QuestionResponse(
        id=question.id,
        repo_id=question.repo_id,
        question=question.text,
        type=question.type.value if hasattr(question.type, 'value') else question.type,
        asked_at=question.asked_at.isoformat(),
        answer=answer_response
    )