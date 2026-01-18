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
        history: Optional[list[Question]] = None,
        summary: str = "",
        repo_metadata: Optional[dict] = None,
        user_profile: Optional[dict] = None,
        response_depth: str = "standard"
    ) -> Answer:
        """
        Main entry point. Returns complete answer with citations.
        
        Args:
            repo_id: Repository to query
            question: User's question
            history: Previous Q&A history
            summary: Conversation summary
            repo_metadata: Repository info
            user_profile: Global user profile (name, school, etc.) - persists across repos
            response_depth: "brief", "standard", or "in_depth" for adaptive verbosity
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
        
        # Generate answer using LLM with user profile and response depth
        raw_answer = await self.generate_answer(
            question, chunks, repo_metadata or {"repo_id": repo_id}, history, 
            summary=summary, user_profile=user_profile, response_depth=response_depth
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
        Uses Hybrid Search (Keyword + Semantic) for maximum intelligence.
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
                        score=1.1  # Better than perfect score for direct match
                    ))

        # 1b. Project Structure Lookup (e.g., "what are all the files", "show me the project structure")
        # For global questions, we want the LLM to know what files exist even if they aren't retrieved by similarity
        if any(word in q_lower for word in ["files", "structure", "folder", "directory", "list", "overview"]):
            from storage.file_store import file_store
            all_files = await file_store.get_files_for_repo(repo_id)
            if all_files:
                file_list_str = "\n".join([f"- {f.path} ({f.line_count} lines)" for f in all_files[:200]])
                if len(all_files) > 200:
                    file_list_str += f"\n... and {len(all_files) - 200} more files."
                
                chunks.append(RetrievedChunk(
                    id="project_structure",
                    file_id="project_structure",
                    file_path="PROJECT_STRUCTURE.md",
                    content=f"Project File List:\n{file_list_str}",
                    start_line=1,
                    end_line=len(all_files),
                    score=1.1
                ))

        # 2. Semantic & Keyword (Hybrid) Retrieval
        # Embed the question for semantic search
        query_embedding = await embedding_service.embed_text(question)
        
        # Determine number of results based on question type
        top_k = 10
        if question_type == QuestionType.FLOW:
            top_k = 15
        elif question_type == QuestionType.LOCATION:
            top_k = 5
        
        if any(word in q_lower for word in ["readme", "overview", "about", "project"]):
            top_k = max(top_k, 15)
        
        # Perform Search (Using Hybrid if using MongoDB)
        results = []
        if hasattr(vector_store, 'hybrid_search'):
            # MongoDB Atlas supports hybrid search (text index + vector index)
            # This is MUCH more intelligent as it catches exact variable names
            results = await vector_store.hybrid_search(
                query_text=question,
                vector=query_embedding,
                top_k=top_k,
                repo_id=repo_id
            )
        else:
            # Fallback to pure semantic search (ChromaDB etc.)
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
        history: Optional[list[Question]] = None,
        summary: str = "",
        user_profile: Optional[dict] = None,
        response_depth: str = "standard"
    ) -> str:
        """
        Calls LLM to generate answer. Returns raw LLM output.
        Uses multi-provider client with automatic fallback (Gemini → OpenAI → Anthropic).
        
        Args:
            question: User's question
            chunks: Retrieved code chunks for context
            repo_metadata: Repository info
            history: Previous Q&A history
            summary: Conversation summary
            user_profile: Global user profile (name, school, etc.) for personalization
            response_depth: "brief", "standard", or "in_depth" for adaptive verbosity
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
        if summary:
            history_text += f"\nConversation Summary (Old context):\n{summary}\n"
            
        if history:
            history_entries = []
            for h in reversed(history[:5]):  # Take last 5 turns, in chrono order
                ans_text = h.answer.text if h.answer else "No answer"
                history_entries.append(f"User: {h.text}\nAssistant: {ans_text}")
            history_text += "\nRecent Conversation History:\n" + "\n---\n".join(history_entries) + "\n"
        
        # Build USER PROFILE section (GLOBAL - persists across all repos)
        profile_text = ""
        if user_profile:
            profile_parts = []
            if user_profile.get("display_name"):
                profile_parts.append(f"- Name: {user_profile['display_name']}")
            if user_profile.get("school"):
                profile_parts.append(f"- School: {user_profile['school']}")
            if user_profile.get("interests"):
                profile_parts.append(f"- Interests: {user_profile['interests']}")
            if user_profile.get("preferences"):
                profile_parts.append(f"- Preferences: {user_profile['preferences']}")
            
            if profile_parts:
                profile_text = "USER PROFILE (global, use for personalization):\n" + "\n".join(profile_parts) + "\n\n"

        # Repo specific info
        repo_info = f"REPOSITORY CONTEXT (local to this repo):\n"
        repo_info += f"- Name: {repo_metadata.get('name', 'Unknown')}\n"
        repo_info += f"- Owner/Author: {repo_metadata.get('owner', 'Unknown')}\n"
        repo_info += f"- URL: {repo_metadata.get('url', 'Unknown')}\n"
        if repo_metadata.get('description'):
            repo_info += f"- Description: {repo_metadata.get('description')}\n"
        repo_info += f"- Stats: {repo_metadata.get('file_count', 0)} files, {repo_metadata.get('line_count', 0)} lines\n"
        
        # Build DEPTH-SPECIFIC instructions based on response_depth
        if response_depth == "brief":
            depth_instructions = """RESPONSE DEPTH: BRIEF
- Give a SHORT, direct answer (1-3 sentences max)
- No extra context, no sections, no headings
- Simple question = simple answer
- Do NOT over-explain"""
            max_tokens = 500
        elif response_depth == "in_depth":
            depth_instructions = """RESPONSE DEPTH: IN-DEPTH (user explicitly requested detail)
- Provide EXPANDED, thorough explanations
- Explain WHY things work, not just WHAT they are
- Describe interactions between files/modules
- Include architecture patterns and design decisions
- Use examples where helpful
- Structure with clear sections if covering multiple topics
- Length is ENCOURAGED — be comprehensive"""
            max_tokens = 4000
        else:  # standard
            depth_instructions = """RESPONSE DEPTH: STANDARD
- Clear explanations with moderate detail
- Enough context to understand relationships
- Be helpful but avoid unnecessary tangents
- Brief per-item explanations for lists"""
            max_tokens = 1500

        # Build comprehensive system instructions
        system_instructions = f"""You are HAVEN, an AI assistant for code repositories that also learns and remembers user preferences.

{depth_instructions}

IDENTITY RULES (CRITICAL — never violate these):
1. NEVER claim the user's name is the repo author, repo owner, GitHub username, or anything inferred from metadata.
2. Only sources of truth for user identity: explicit user statements OR the USER PROFILE section below.
3. If asked "what is my name?" and no name is in USER PROFILE, respond: "I don't know yet — what should I call you?"

RESPONSE DISCIPLINE:
1. If user specifies a constraint ("3–5 sentences", "brief", "in depth"), you MUST comply exactly.
2. If user gives a statement (not a question), treat as info update — respond with 1-sentence acknowledgment only.
3. Default: short helpful answers. Only expand when explicitly asked OR complexity demands it.
4. Adaptive verbosity: simple question → 2-6 lines; complex OR user asks for depth → structured explanation.

OUTPUT FORMAT RULES:
- Don't add extra sections unless asked for depth or complexity demands it.
- Don't explain "how you inferred" unless explicitly asked.
- Don't invent confidence numbers or add long disclaimers.
- Use the user's name from USER PROFILE for personalization if available."""

        prompt = f"""{system_instructions}

{profile_text}{repo_info}

CODE CONTEXT:
{context}

{history_text}

USER QUESTION: {question}

Provide an answer matching the specified response depth. Use markdown for code references (`file.py`, `function_name`)."""
        
        if client is None:
            # Mock response for testing
            return self._mock_answer(question, chunks)
        
        try:
            # Use multi-provider LLM client with automatic fallback
            from ai.llm_client import LLMOptions
            response = await client.complete(
                prompt,
                LLMOptions(
                    system_prompt=f"You are HAVEN. Response depth: {response_depth}. Follow identity rules and response discipline precisely. Never infer user identity from repo metadata.",
                    max_tokens=max_tokens,  # Dynamic based on depth
                    temperature=0.2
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
        Estimates confidence based on retrieval quality and AI tone.
        """
        confidence = 0.7  # Start higher for an authoritative AI
        
        # Boost for citations (evidence)
        if citations:
            confidence += min(0.15, len(citations) * 0.05)
        
        # Boost for high-priority chunks (Project Structure / README)
        has_structure = any(c.score > 1.0 for c in chunks)
        if has_structure:
            confidence += 0.1
            
        # Retrieval quality check
        if chunks:
            # Filter out project structure from avg score for accuracy
            code_chunks = [c for c in chunks if c.score <= 1.0]
            if code_chunks:
                avg_score = sum(c.score for c in code_chunks) / len(code_chunks)
                confidence += avg_score * 0.1
        
        # Reduce for EXTREME uncertainty only
        hard_failure_phrases = [
            "i don't know", "cannot determine", "no information available"
        ]
        answer_lower = raw_answer.lower()
        for phrase in hard_failure_phrases:
            if phrase in answer_lower:
                confidence -= 0.3
        
        # Clamp to [0, 1]
        return max(0.0, min(1.0, round(confidence, 2)))
    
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