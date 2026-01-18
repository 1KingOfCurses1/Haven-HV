"""
Question Store
==============

Persists Q&A history for repositories.

This module handles saving and retrieving questions and answers,
enabling features like:
- Viewing past questions
- Avoiding re-asking similar questions
- Analytics on common question patterns
- Building training data for model improvement

STORAGE STRATEGY:
-----------------
Questions are stored in MongoDB along with their answers.
Each question is associated with a repository.

COLLECTIONS:
------------
- questions: Stores questions with embedded answers

FUNCTIONS:
----------
- save_question(): Persist a question and its answer
- get_question(): Retrieve a specific question by ID
- get_questions_for_repo(): Get all questions for a repository
- search_similar_questions(): Find similar past questions
- delete_question(): Remove a question and its answer
- get_question_stats(): Get statistics about questions

USAGE EXAMPLE:
--------------
    from storage.question_store import question_store
    
    # Save a Q&A pair
    await question_store.save_question(question, answer)
    
    # Get history
    history = await question_store.get_questions_for_repo("my-repo")

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from datetime import datetime
from typing import Optional
import uuid

from storage.mongodb import get_collection
from models.question import Question, Answer, Citation, QuestionType


# =============================================================================
# QUESTION STORE CLASS
# =============================================================================

class QuestionStore:
    """Manages persistence of Q&A history."""
    
    async def save_question(
        self,
        question: Question,
        answer: Optional[Answer] = None
    ) -> str:
        """
        Saves a question and optionally its answer.
        
        Args:
            question: The Question object to save
            answer: Optional Answer object to save with the question
        
        Returns:
            The question ID
        """
        questions = get_collection("questions")
        
        # Build question document
        question_doc = {
            "_id": question.id,
            "repo_id": question.repo_id,
            "text": question.text,
            "type": question.type.value,
            "asked_at": question.asked_at,
            "answer": None
        }
        
        # Embed answer if provided
        if answer:
            citations_data = [
                {
                    "id": c.id,
                    "file_path": c.file_path,
                    "start_line": c.start_line,
                    "end_line": c.end_line,
                    "code_snippet": c.code_snippet,
                    "explanation": c.explanation,
                    "relevance_score": c.relevance_score
                }
                for c in answer.citations
            ]
            
            question_doc["answer"] = {
                "id": answer.id,
                "question_id": question.id,
                "text": answer.text,
                "confidence": answer.confidence,
                "generated_at": answer.generated_at,
                "citations": citations_data
            }
        
        await questions.insert_one(question_doc)
        return question.id
    
    async def save_answer(self, answer: Answer) -> str:
        """
        Saves or updates an answer for an existing question.
        
        Args:
            answer: The Answer object to save
        
        Returns:
            The answer ID
        """
        questions = get_collection("questions")
        
        citations_data = [
            {
                "id": c.id,
                "file_path": c.file_path,
                "start_line": c.start_line,
                "end_line": c.end_line,
                "code_snippet": c.code_snippet,
                "explanation": c.explanation,
                "relevance_score": c.relevance_score
            }
            for c in answer.citations
        ]
        
        answer_doc = {
            "id": answer.id,
            "question_id": answer.question_id,
            "text": answer.text,
            "confidence": answer.confidence,
            "generated_at": answer.generated_at,
            "citations": citations_data
        }
        
        await questions.update_one(
            {"_id": answer.question_id},
            {"$set": {"answer": answer_doc}}
        )
        
        return answer.id
    
    async def get_question(self, question_id: str) -> Optional[Question]:
        """
        Retrieves a question by ID.
        
        Args:
            question_id: The question ID to retrieve
        
        Returns:
            Question object or None if not found
        """
        questions = get_collection("questions")
        doc = await questions.find_one({"_id": question_id})
        
        if not doc:
            return None
        
        return self._doc_to_question(doc)
    
    async def get_questions_for_repo(
        self,
        repo_id: str,
        limit: int = 50,
        offset: int = 0,
        include_answers: bool = True
    ) -> list[Question]:
        """
        Gets all questions for a repository.
        
        Args:
            repo_id: The repository ID
            limit: Maximum number of questions to return
            offset: Offset for pagination
            include_answers: Whether to include answers
        
        Returns:
            List of Question objects
        """
        questions_collection = get_collection("questions")
        
        cursor = (
            questions_collection
            .find({"repo_id": repo_id})
            .sort("asked_at", -1)
            .skip(offset)
            .limit(limit)
        )
        
        results = []
        async for doc in cursor:
            question = self._doc_to_question(doc)
            
            if include_answers and doc.get("answer"):
                question.answer = self._doc_to_answer(doc["answer"])
            
            results.append(question)
        
        return results
    
    async def search_similar_questions(
        self,
        repo_id: str,
        query: str,
        limit: int = 5
    ) -> list[Question]:
        """
        Finds questions similar to the given query.
        
        Uses simple text matching. For better results,
        consider using embeddings for semantic similarity.
        
        Args:
            repo_id: The repository ID
            query: The search query
            limit: Maximum results
        
        Returns:
            List of similar questions
        """
        questions = get_collection("questions")
        
        # Simple regex search
        cursor = (
            questions
            .find({
                "repo_id": repo_id,
                "text": {"$regex": query, "$options": "i"}
            })
            .sort("asked_at", -1)
            .limit(limit)
        )
        
        results = []
        async for doc in cursor:
            results.append(self._doc_to_question(doc))
        
        return results
    
    async def delete_question(self, question_id: str) -> bool:
        """
        Deletes a question and its answer.
        
        Args:
            question_id: The question ID to delete
        
        Returns:
            True if deleted, False if not found
        """
        questions = get_collection("questions")
        result = await questions.delete_one({"_id": question_id})
        return result.deleted_count > 0
    
    async def delete_questions_for_repo(self, repo_id: str) -> int:
        """
        Deletes all questions for a repository.
        
        Args:
            repo_id: The repository ID
        
        Returns:
            Number of questions deleted
        """
        questions = get_collection("questions")
        result = await questions.delete_many({"repo_id": repo_id})
        return result.deleted_count
    
    async def get_question_stats(self, repo_id: str) -> dict:
        """
        Gets statistics about questions for a repository.
        
        Args:
            repo_id: The repository ID
        
        Returns:
            Dictionary with statistics
        """
        questions = get_collection("questions")
        
        cursor = questions.find({"repo_id": repo_id})
        
        total = 0
        answered = 0
        type_counts = {}
        confidences = []
        
        async for doc in cursor:
            total += 1
            q_type = doc.get("type", "general")
            type_counts[q_type] = type_counts.get(q_type, 0) + 1
            
            if doc.get("answer"):
                answered += 1
                confidence = doc["answer"].get("confidence", 0)
                if confidence:
                    confidences.append(confidence)
        
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
        
        return {
            "total_questions": total,
            "answered": answered,
            "unanswered": total - answered,
            "by_type": type_counts,
            "average_confidence": avg_confidence
        }
    
    async def count_questions(self, repo_id: Optional[str] = None) -> int:
        """
        Counts questions, optionally filtered by repository.
        
        Args:
            repo_id: Optional repository ID to filter by
        
        Returns:
            Count of questions
        """
        questions = get_collection("questions")
        query = {"repo_id": repo_id} if repo_id else {}
        return await questions.count_documents(query)
    
    def _doc_to_question(self, doc: dict) -> Question:
        """Converts MongoDB document to Question model."""
        return Question(
            id=doc["_id"],
            repo_id=doc["repo_id"],
            text=doc["text"],
            type=QuestionType(doc.get("type", "general")),
            asked_at=doc.get("asked_at", datetime.utcnow())
        )
    
    def _doc_to_answer(self, doc: dict) -> Answer:
        """Converts embedded answer document to Answer model."""
        citations = []
        for c_data in doc.get("citations", []):
            citation = Citation(
                id=c_data.get("id", str(uuid.uuid4())),
                file_path=c_data["file_path"],
                start_line=c_data["start_line"],
                end_line=c_data["end_line"],
                code_snippet=c_data.get("code_snippet", ""),
                explanation=c_data.get("explanation", ""),
                relevance_score=c_data.get("relevance_score", 0.0)
            )
            citations.append(citation)
        
        return Answer(
            id=doc["id"],
            question_id=doc["question_id"],
            text=doc["text"],
            citations=citations,
            confidence=doc.get("confidence", 0.0),
            generated_at=doc.get("generated_at", datetime.utcnow())
        )


# Singleton instance
question_store = QuestionStore()
