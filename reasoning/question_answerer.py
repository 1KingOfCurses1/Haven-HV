"""
Question Answerer
=================

Orchestrates the Q&A pipeline: retrieval → LLM → citation formatting.

This module is the brain of the Q&A system, coordinating the entire flow
from receiving a natural language question to producing a cited answer.
It combines retrieval-augmented generation (RAG) with intelligent
question classification.

Q&A PIPELINE:
-------------
1. CLASSIFY: Determine question type to optimize retrieval
2. RETRIEVE: Find relevant code chunks via vector similarity
3. GENERATE: Use LLM to produce answer from context
4. CITE: Extract and format source code citations
5. CONFIDENCE: Estimate answer reliability

QUESTION TYPES:
---------------
- LOCATION: "Where is X defined?" → Fewer results needed
- EXPLANATION: "What does X do?" → Standard retrieval
- FLOW: "What happens when...?" → More context needed
- COMPARISON: "Should I use A or B?" → Multiple searches
- GENERAL: Default for unclassified questions

RETRIEVAL STRATEGY:
-------------------
Each question type has optimized retrieval parameters:
- LOCATION: top_k=5 (precise, fewer results)
- FLOW: top_k=15 (needs more context)
- Others: top_k=10 (balanced)

CITATION PARSING:
-----------------
The LLM is prompted to cite sources using [file:line] format.
The parser:
1. Extracts citation patterns from LLM output
2. Matches patterns to actual retrieved chunks
3. Falls back to implicit citations if none found

CONFIDENCE SCORING:
-------------------
Confidence (0-1) is calculated from:
+ Number of supporting citations
+ Similarity scores of retrieved chunks
- Presence of uncertainty phrases ("might be", "unclear")

CLASSES:
--------
- QuestionAnswerer: Main orchestrator class

METHODS:
--------
- answer(): Main entry point, returns complete Answer
- classify_question(): Determine question type
- retrieve_for_question(): Get relevant code chunks
- generate_answer(): Call LLM with context
- parse_citations(): Extract citations from LLM output
- calculate_confidence(): Estimate answer reliability

USAGE EXAMPLE:
--------------
    from reasoning.question_answerer import question_answerer
    
    answer = await question_answerer.answer(
        repo_id="my-repo",
        question="Where is authentication handled?"
    )
    print(answer.text)
    print(f"Confidence: {answer.confidence}")
    for citation in answer.citations:
        print(f"  - {citation.file_path}:{citation.start_line}")

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import re
from typing import Optional

from models.question import (
    Question, Answer, Citation, QuestionType, RetrievedChunk
)
from models.file import FileNode
from ai.embedding_service import embedding_service
from storage.vector_store import vector_store, VectorItem
from core.config import config
import uuid


class QuestionAnswerer:
    """Orchestrates the Q&A pipeline for code understanding."""
    
    def __init__(self):
        self._llm_client = None
    
    async def _get_llm_client(self):
        """Get the LLM client (uses existing multi-provider client with fallback)."""
        if self._llm_client is None:
            from ai.llm_client import llm_client
            self._llm_client = llm_client
        return self._llm_client
    
    async def answer(
        self, 
        repo_id: str, 
        question: str,
        history: Optional[list[Question]] = None
    ) -> Answer:
        """
        Main entry point. Returns complete answer with citations.
        """
        # Create question object
        q = Question(
            repo_id=repo_id,
            text=question,
            type=self.classify_question(question)
        )
        
        # Retrieve relevant code chunks
        chunks = await self.retrieve_for_question(
            repo_id, question, q.type
        )
        
        # Generate answer using LLM
        raw_answer = await self.generate_answer(
            question, chunks, {"repo_id": repo_id}, history
        )
        
        # Parse citations from the answer
        citations = self.parse_citations(raw_answer, chunks)
        
        # Calculate confidence
        confidence = self.calculate_confidence(raw_answer, citations, chunks)
        
        return Answer(
            question_id=q.id,
            text=raw_answer,
            citations=citations,
            confidence=confidence
        )
    
    async def answer_with_full_context(
        self, 
        repo_id: str, 
        question: str,
        history: Optional[list[Question]] = None
    ) -> Answer:
        """
        Uses Gemini 1.5 Pro to analyze the entire repository at once.
        Best for repos < 500K tokens (~2MB of code).
        
        This bypasses RAG entirely, giving Gemini full visibility into
        the entire codebase for comprehensive architectural understanding.
        
        Args:
            repo_id: Repository ID
            question: User's question
            history: Conversation history (optional)
        
        Returns:
            Answer with full-context analysis
        """
        # Get all files from the repository
        from storage.file_store import file_store
        files = await file_store.get_files_by_repo(repo_id)
        
        if not files:
            return Answer(
                question_id=str(uuid.uuid4()),
                text="No files found in this repository.",
                citations=[],
                confidence=0.0
            )
        
        # Build full repository content
        full_content_parts = []
        total_chars = 0
        max_chars = 3_600_000  # ~900K tokens at 4 chars/token, leaving room for prompt
        
        for file in files:
            # Skip binary/large files
            if not file.content or len(file.content) > 100_000:
                continue
            
            file_section = f"\n### {file.path}\n```\n{file.content}\n```\n"
            
            # Check if adding this file exceeds limit
            if total_chars + len(file_section) > max_chars:
                full_content_parts.append(f"\n... and {len(files) - len(full_content_parts)} more files (truncated for context limit)")
                break
            
            full_content_parts.append(file_section)
            total_chars += len(file_section)
        
        full_content = "".join(full_content_parts)
        
        # Estimate tokens (rough: 4 chars = 1 token)
        estimated_tokens = total_chars // 4
        
        # Check if repo fits in context
        if estimated_tokens > 900_000:
            # Fall back to RAG
            print(f"Repository too large ({estimated_tokens} tokens), falling back to RAG")
            return await self.answer(repo_id, question, history)
        
        # Use long-context model
        llm = await self._get_llm_client()
        
        try:
            response = await llm.complete_with_full_context(full_content, question)
            
            # Parse citations from the response
            citations = self.parse_citations(response.content, [])
            
            # Higher confidence for full-context analysis
            confidence = 0.85 if len(response.content) > 100 else 0.5
            
            return Answer(
                question_id=str(uuid.uuid4()),
                text=response.content,
                citations=citations,
                confidence=confidence,
                metadata={
                    "mode": "full_context",
                    "model": config.llm.long_context_model,
                    "files_analyzed": len(full_content_parts),
                    "estimated_tokens": estimated_tokens
                }
            )
        except Exception as e:
            print(f"Long-context analysis failed: {e}, falling back to RAG")
            return await self.answer(repo_id, question, history)
    
    def classify_question(self, question: str) -> QuestionType:
        """
        Classifies question to optimize retrieval strategy.
        """
        q_lower = question.lower()
        
        # Location questions
        if any(word in q_lower for word in ["where", "locate", "find", "which file"]):
            return QuestionType.LOCATION
        
        # Explanation questions
        if any(word in q_lower for word in ["what does", "explain", "how does", "what is"]):
            return QuestionType.EXPLANATION
        
        # Flow questions
        if any(word in q_lower for word in ["what happens", "flow", "when", "process"]):
            return QuestionType.FLOW
        
        # Comparison questions
        if any(word in q_lower for word in ["should i use", "difference between", "vs", "compare"]):
            return QuestionType.COMPARISON
        
        return QuestionType.GENERAL
    
    async def retrieve_for_question(
        self,
        repo_id: str,
        question: str,
        question_type: QuestionType
    ) -> list[RetrievedChunk]:
        """
        Retrieves code chunks optimized for question type.
        """
        chunks = []
        q_lower = question.lower()
        
        # 1. Direct File Lookup (e.g., "show me the README")
        # If the question mentions "README" or a specific file, fetch it directly
        potential_files = []
        if "readme" in q_lower:
            potential_files.append("README.md")
            potential_files.append("README")
        
        # Check if any words look like file names with extensions
        words = re.findall(r'[\w\.-]+\.\w+', q_lower)
        potential_files.extend(words)
        
        if potential_files:
            from storage.file_store import file_store
            for file_path in set(potential_files):
                f = await file_store.get_file_by_path(repo_id, file_path)
                if not f:
                    # Try partial match if not found exactly
                    search_results = await file_store.search_files(repo_id, file_path)
                    if search_results:
                        f = search_results[0]
                
                if f:
                    # Add as a "special" high-priority chunk (limited to first 2000 chars to avoid blowup)
                    chunks.append(RetrievedChunk(
                        id=f.id,
                        file_id=f.id,
                        file_path=f.path,
                        content=f.content[:2000] + ("..." if len(f.content) > 2000 else ""),
                        start_line=1,
                        end_line=min(100, f.line_count),
                        score=1.0  # Perfect score for direct match
                    ))

        # 2. Semantic Retrieval
        # Embed the question
        query_embedding = await embedding_service.embed_text(question)
        
        # Determine number of results based on question type
        top_k = 10
        if question_type == QuestionType.FLOW:
            top_k = 15
        elif question_type == QuestionType.LOCATION:
            top_k = 5
        
        if any(word in q_lower for word in ["readme", "overview", "about", "project"]):
            top_k = max(top_k, 15)
        
        # Query vector store
        results = await vector_store.query(
            vector=query_embedding,
            top_k=top_k,
            filter={"repo_id": repo_id}
        )
        
        # Convert to RetrievedChunk objects (avoid duplicates from direct lookup)
        existing_paths = {c.file_path for c in chunks}
        for result in results:
            path = result.metadata.get("file_path", "")
            if path in existing_paths and len(chunks) > 0:
                continue
                
            chunk = RetrievedChunk(
                id=result.id,
                file_id=result.metadata.get("file_id", ""),
                file_path=path,
                content=result.metadata.get("content", ""),
                start_line=result.metadata.get("start_line", 0),
                end_line=result.metadata.get("end_line", 0),
                score=result.score,
                entity_id=result.metadata.get("entity_id"),
                entity_name=result.metadata.get("entity_name")
            )
            chunks.append(chunk)
        
        return chunks
    
    async def generate_answer(
        self,
        question: str,
        chunks: list[RetrievedChunk],
        repo_metadata: dict,
        history: Optional[list[Question]] = None
    ) -> str:
        """
        Calls LLM to generate answer. Returns raw LLM output.
        Uses multi-provider client with automatic fallback (Gemini → OpenAI → Anthropic).
        """
        client = await self._get_llm_client()
        
        # Build context from chunks
        context_parts = []
        for i, chunk in enumerate(chunks):
            context_parts.append(
                f"[{i+1}] File: {chunk.file_path} (lines {chunk.start_line}-{chunk.end_line})\n"
                f"```\n{chunk.content}\n```"
            )
        
        context = "\n\n".join(context_parts)
        
        # Format history
        history_text = ""
        if history:
            history_entries = []
            for h in reversed(history[:5]):  # Take last 5 turn, in chrono order
                ans_text = h.answer.text if h.answer else "No answer"
                history_entries.append(f"User: {h.text}\nAssistant: {ans_text}")
            history_text = "\n\nConversation History:\n" + "\n---\n".join(history_entries) + "\n"

        prompt = f"""You are a code assistant and technical writer. Answer the following question about the codebase.
Use the provided code snippets and documentation (like README files) as context.

If the user asks for the README or an overview, and a README file is provided in the context, 
summarize it clearly. If you don't see the README in the context but see relevant code, 
answer based on the code. Do NOT output any citations, line numbers, or brackets like [file:line]. answer only in plain text.

Context:
{context}

{history_text}
Question: {question}

Answer:"""
        
        if client is None:
            # Mock response for testing
            return self._mock_answer(question, chunks)
        
        try:
            # Use multi-provider LLM client with automatic fallback
            from ai.llm_client import LLMOptions
            response = await client.complete(
                prompt,
                LLMOptions(
                    system_prompt="You are a helpful code assistant that answers questions about codebases.",
                    max_tokens=config.llm.max_tokens,
                    temperature=config.llm.temperature
                )
            )
            return response.content
        except Exception as e:
            print(f"LLM error: {e}")
            return self._mock_answer(question, chunks)
    
    def parse_citations(
        self, 
        raw_answer: str, 
        chunks: list[RetrievedChunk]
    ) -> list[Citation]:
        """
        Parses citation references from LLM output.
        Matches [file:line] patterns to actual chunks.
        """
        citations = []
        
        # Pattern: [file_path:line] or [file_path]
        pattern = r'\[([^\]]+?):?(\d+)?\]'
        matches = re.findall(pattern, raw_answer)
        
        for file_ref, line_ref in matches:
            # Find matching chunk
            for chunk in chunks:
                if file_ref in chunk.file_path:
                    citation = Citation(
                        file_path=chunk.file_path,
                        start_line=chunk.start_line,
                        end_line=chunk.end_line,
                        code_snippet=chunk.content[:200],  # Truncate
                        explanation="",
                        relevance_score=chunk.score
                    )
                    citations.append(citation)
                    break
        
        # If no explicit citations found, add top chunks as implicit citations
        if not citations and chunks:
            for chunk in chunks[:3]:
                citation = Citation(
                    file_path=chunk.file_path,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    code_snippet=chunk.content[:200],
                    explanation="Relevant code section",
                    relevance_score=chunk.score
                )
                citations.append(citation)
        
        return citations
    
    def calculate_confidence(
        self,
        raw_answer: str,
        citations: list[Citation],
        chunks: list[RetrievedChunk]
    ) -> float:
        """
        Estimates confidence based on various factors.
        """
        confidence = 0.5  # Base confidence
        
        # Boost for citations
        if citations:
            confidence += min(0.2, len(citations) * 0.05)
        
        # Boost for high relevance scores
        if chunks:
            avg_score = sum(c.score for c in chunks) / len(chunks)
            confidence += avg_score * 0.2
        
        # Reduce for uncertainty phrases
        uncertainty_phrases = [
            "i'm not sure", "might be", "possibly", "unclear",
            "i don't know", "cannot determine"
        ]
        answer_lower = raw_answer.lower()
        for phrase in uncertainty_phrases:
            if phrase in answer_lower:
                confidence -= 0.1
        
        # Clamp to [0, 1]
        return max(0.0, min(1.0, confidence))
    
    def _mock_answer(
        self, 
        question: str, 
        chunks: list[RetrievedChunk]
    ) -> str:
        """Mock answer for testing without LLM."""
        if not chunks:
            return "I couldn't find relevant code to answer this question."
        
        top_chunk = chunks[0]
        return (
            f"Based on the codebase, I found relevant code in "
            f"[{top_chunk.file_path}:{top_chunk.start_line}].\n\n"
            f"The code shows:\n```\n{top_chunk.content[:300]}...\n```\n\n"
            f"This appears to be related to your question about: {question}"
        )


# Singleton instance
question_answerer = QuestionAnswerer()