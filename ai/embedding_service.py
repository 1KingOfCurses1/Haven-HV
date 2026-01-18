"""
Embedding Service
=================

Generates vector embeddings for code chunks and stores them for retrieval.

This module is responsible for converting source code into high-dimensional
vector representations (embeddings) that capture semantic meaning. These
embeddings enable semantic search - finding code based on meaning rather
than just keyword matching.

KEY CONCEPTS:
-------------
1. Embeddings: Dense vector representations (1536 dimensions by default)
   that encode the semantic meaning of code. Similar code produces
   similar vectors (close in vector space).

2. Chunking: Large files are split into smaller pieces to:
   - Stay within token limits of the embedding model
   - Provide more granular search results
   - Improve retrieval precision

3. Entity Embeddings: Individual functions/classes are embedded separately
   with their signature and docstring for better retrieval of specific
   code elements.

WORKFLOW:
---------
1. embed_repository() - Main entry point for processing entire repos
2. Files are chunked via chunk_file()
3. Each chunk/entity is embedded via embed_text() or embed_batch()
4. Results are stored in vector database for later retrieval

CLASSES:
--------
- CodeChunk: Represents a piece of code before embedding
- EmbeddedChunk: Represents a piece of code after embedding (with vector)
- EmbeddingService: Main service class for generating embeddings

DEPENDENCIES:
-------------
- Google Gemini API for text-embedding-004 model (default)
- OpenAI API for text-embedding-3-small model (optional)
- Falls back to mock embeddings if API unavailable (for testing)

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional
from pydantic import BaseModel, Field
import uuid

from models.file import FileNode, CodeEntity
from core.config import config


class CodeChunk(BaseModel):
    """A chunk of code for embedding."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_id: str
    content: str
    start_line: int
    end_line: int
    entity_id: Optional[str] = None


class EmbeddedChunk(BaseModel):
    """A code chunk with its embedding vector."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    repo_id: str
    file_id: str
    entity_id: Optional[str] = None
    content: str
    start_line: int
    end_line: int
    embedding: list[float] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class EmbeddingService:
    """Service for generating and managing code embeddings."""
    
    def __init__(self):
        self._client = None
        self._genai = None
        self._model = config.embedding.model
        self._dimensions = config.embedding.dimensions
        self._provider = config.embedding.provider
    
    def _get_gemini_client(self):
        """Lazy initialization of Gemini client using new google.genai SDK."""
        if self._genai is None:
            try:
                from google import genai
                api_key = config.embedding.api_key or config.llm.api_key
                if not api_key:
                    print("WARNING: No API key found for embeddings. Using mock embeddings.")
                    return None
                self._genai = genai.Client(api_key=api_key)
                print("SUCCESS: Gemini embedding client initialized")
            except ImportError:
                print("ERROR: google-genai not installed. Run: pip install google-genai")
                self._genai = None
            except Exception as e:
                print(f"WARNING: Gemini embedding initialization error: {e}")
                self._genai = None
        return self._genai
    
    async def _get_openai_client(self):
        """Lazy initialization of OpenAI client."""
        if self._client is None:
            try:
                from openai import AsyncOpenAI
                self._client = AsyncOpenAI(api_key=config.embedding.api_key or config.llm.api_key)
            except Exception:
                # Fallback: will use mock embeddings
                self._client = None
        return self._client
    
    async def embed_repository(
        self,
        repo_id: str,
        files: list[FileNode],
        entities: list[CodeEntity]
    ) -> list[EmbeddedChunk]:
        """
        Main entry point. Embeds all files and entities for a repository.
        Chunks large files, batches API calls for efficiency.
        """
        all_chunks = []
        
        # Process each file
        for file in files:
            chunks = await self.embed_file(file, repo_id)
            all_chunks.extend(chunks)
        
        # Also embed individual entities for more precise retrieval
        file_map = {f.id: f for f in files}
        for entity in entities:
            file = file_map.get(entity.file_id)
            if file:
                chunk = await self.embed_entity(entity, file, repo_id)
                if chunk:
                    all_chunks.append(chunk)
        
        return all_chunks
    
    async def embed_file(
        self, 
        file: FileNode, 
        repo_id: str
    ) -> list[EmbeddedChunk]:
        """
        Chunks a file and generates embeddings for each chunk.
        """
        chunks = self.chunk_file(file)
        embedded_chunks = []
        
        # Batch embed all chunks
        if chunks:
            texts = [c.content for c in chunks]
            embeddings = await self.embed_batch(texts)
            
            for chunk, embedding in zip(chunks, embeddings):
                embedded = EmbeddedChunk(
                    id=chunk.id,
                    repo_id=repo_id,
                    file_id=file.id,
                    entity_id=chunk.entity_id,
                    content=chunk.content,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    embedding=embedding,
                    metadata={
                        "file_path": file.path,
                        "language": file.language,
                        "type": "chunk"
                    }
                )
                embedded_chunks.append(embedded)
        
        return embedded_chunks
    
    async def embed_entity(
        self, 
        entity: CodeEntity, 
        file: FileNode,
        repo_id: str
    ) -> Optional[EmbeddedChunk]:
        """
        Generates embedding for a single code entity (function, class).
        """
        # Extract entity content from file
        lines = file.content.split("\n")
        start_idx = max(0, entity.start_line - 1)
        end_idx = min(len(lines), entity.end_line)
        content = "\n".join(lines[start_idx:end_idx])
        
        if not content.strip():
            return None
        
        # Include signature and docstring for better context
        text_to_embed = f"{entity.signature}\n"
        if entity.docstring:
            text_to_embed += f'"""{entity.docstring}"""\n'
        text_to_embed += content
        
        embedding = await self.embed_text(text_to_embed, is_query=False)
        
        return EmbeddedChunk(
            repo_id=repo_id,
            file_id=file.id,
            entity_id=entity.id,
            content=content,
            start_line=entity.start_line,
            end_line=entity.end_line,
            embedding=embedding,
            metadata={
                "file_path": file.path,
                "language": file.language,
                "type": "entity",
                "entity_name": entity.name,
                "entity_type": entity.type.value
            }
        )
    
    async def embed_text(self, text: str, is_query: bool = True) -> list[float]:
        """
        Generates embedding vector for arbitrary text.
        By default uses RETRIEVAL_QUERY task type.
        """
        if self._provider == "gemini":
            return await self._embed_text_gemini(text, is_query)
        else:
            return await self._embed_text_openai(text)
    
    async def _embed_text_gemini(self, text: str, is_query: bool = True) -> list[float]:
        """Generate embedding using Gemini API (new google.genai SDK)."""
        client = self._get_gemini_client()
        
        if client is None:
            return self._mock_embedding(text)
        
        try:
            task_type = "RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
            
            result = client.models.embed_content(
                model=self._model,
                contents=text,
                config={
                    "task_type": task_type
                }
            )
            return result.embeddings[0].values
        except Exception as e:
            print(f"Gemini embedding error: {e}")
            return self._mock_embedding(text)
    
    async def _embed_text_openai(self, text: str) -> list[float]:
        """Generate embedding using OpenAI API."""
        client = await self._get_openai_client()
        
        if client is None:
            return self._mock_embedding(text)
        
        try:
            response = await client.embeddings.create(
                model=self._model,
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"OpenAI embedding error: {e}")
            return self._mock_embedding(text)
    
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Generates embeddings for multiple texts.
        """
        if not texts:
            return []
        
        # Use Gemini for embeddings by default
        if self._provider == "gemini":
            return await self._embed_batch_gemini(texts)
        else:
            return await self._embed_batch_openai(texts)
    
    async def _embed_batch_gemini(self, texts: list[str]) -> list[list[float]]:
        """Batch embedding using Gemini API (new google.genai SDK)."""
        client = self._get_gemini_client()
        
        if client is None:
            return [self._mock_embedding(t) for t in texts]
        
        try:
            # New SDK supports true batching
            result = client.models.embed_content(
                model=self._model,
                contents=texts,
                config={
                    "task_type": "RETRIEVAL_DOCUMENT"
                }
            )
            return [e.values for e in result.embeddings]
        except Exception as e:
            print(f"Gemini batch embedding error: {e}")
            return [self._mock_embedding(t) for t in texts]
    
    async def _embed_batch_openai(self, texts: list[str]) -> list[list[float]]:
        """Batch embedding using OpenAI API."""
        client = await self._get_openai_client()
        
        if client is None:
            return [self._mock_embedding(t) for t in texts]
        
        try:
            # OpenAI API limits batch size
            batch_size = 100
            all_embeddings = []
            
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                response = await client.embeddings.create(
                    model=self._model,
                    input=batch
                )
                all_embeddings.extend([d.embedding for d in response.data])
            
            return all_embeddings
        except Exception as e:
            print(f"OpenAI batch embedding error: {e}")
            return [self._mock_embedding(t) for t in texts]
    
    def chunk_file(
        self, 
        file: FileNode, 
        max_tokens: int = 500
    ) -> list[CodeChunk]:
        """
        Splits file into chunks of appropriate size for embedding.
        """
        if not file.content.strip():
            return []
        
        lines = file.content.split("\n")
        
        # Approximate tokens per line (rough estimate: 10 tokens per line)
        tokens_per_line = 10
        max_lines = max_tokens // tokens_per_line
        
        # If file is small enough, return as single chunk
        if len(lines) <= max_lines:
            return [CodeChunk(
                file_id=file.id,
                content=file.content,
                start_line=1,
                end_line=len(lines)
            )]
        
        # Split into overlapping chunks
        chunks = []
        overlap = max(5, max_lines // 10)  # 10% overlap
        
        i = 0
        while i < len(lines):
            end = min(i + max_lines, len(lines))
            chunk_content = "\n".join(lines[i:end])
            
            chunks.append(CodeChunk(
                file_id=file.id,
                content=chunk_content,
                start_line=i + 1,
                end_line=end
            ))
            
            i = end - overlap
            if i >= len(lines) - overlap:
                break
        
        return chunks
    
    def _mock_embedding(self, text: str) -> list[float]:
        """
        Creates a deterministic mock embedding for testing.
        Uses simple hash-based approach.
        """
        import hashlib
        
        # Create hash of text
        hash_obj = hashlib.sha256(text.encode())
        hash_bytes = hash_obj.digest()
        
        # Convert to floats normalized to [-1, 1]
        embedding = []
        for i in range(self._dimensions):
            byte_idx = i % len(hash_bytes)
            val = (hash_bytes[byte_idx] / 127.5) - 1.0
            embedding.append(val)
        
        return embedding


# Singleton instance
embedding_service = EmbeddingService()