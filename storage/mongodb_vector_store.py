"""
MongoDB Atlas Vector Store
==========================

Vector store implementation using MongoDB Atlas Vector Search.

This module provides an alternative to ChromaDB using MongoDB Atlas,
which offers:
- Unified storage for metadata and embeddings
- Hybrid search (keyword + semantic)
- Cloud-native managed infrastructure
- Free tier available

SETUP INSTRUCTIONS:
-------------------
1. Create a free MongoDB Atlas account: https://cloud.mongodb.com/
2. Create a cluster (M0 free tier works)
3. Create a database user with read/write permissions
4. Whitelist your IP or use 0.0.0.0/0 for any IP
5. Get your connection string from "Connect > Drivers > Python"
6. Add to .env:
   MONGODB_URI=mongodb+srv://<user>:<password>@cluster.mongodb.net/haven?retryWrites=true
   MONGODB_DATABASE=haven

7. Create Vector Search Index in Atlas:
   - Go to your cluster > Atlas Search > Create Search Index
   - Choose JSON Editor
   - Index name: vector_index
   - Collection: code_embeddings
   - Definition:
   {
     "fields": [
       {
         "type": "vector",
         "path": "embedding",
         "numDimensions": 768,
         "similarity": "cosine"
       }
     ]
   }

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import os
from typing import Optional, List
from pydantic import BaseModel, Field
import uuid

from core.config import config


class MongoVectorItem(BaseModel):
    """An item to store in MongoDB Atlas."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    repo_id: str
    file_id: str = ""
    file_path: str
    content: str
    start_line: int = 0
    end_line: int = 0
    embedding: List[float]
    metadata: dict = Field(default_factory=dict)


class MongoVectorResult(BaseModel):
    """A result from vector similarity search."""
    id: str
    score: float
    content: str
    file_path: str
    file_id: str = ""
    start_line: int = 0
    end_line: int = 0
    metadata: dict = Field(default_factory=dict)


class MongoDBVectorStore:
    """
    Vector store using MongoDB Atlas Vector Search.
    
    Provides semantic similarity search with optional hybrid search
    combining keyword and vector approaches.
    
    Requires:
    1. MongoDB Atlas cluster (free tier works)
    2. Vector Search index on 'embedding' field
    """
    
    def __init__(self):
        self._client = None
        self._db = None
        self._collection = None
        self._initialized = False
    
    async def _get_collection(self):
        """Lazy async initialization of MongoDB connection."""
        if self._collection is not None:
            return self._collection
            
        try:
            from motor.motor_asyncio import AsyncIOMotorClient
            
            uri = os.environ.get("MONGODB_URI", "")
            if not uri:
                uri = getattr(config.vector_store, 'mongodb_uri', '')
            
            if not uri:
                raise ValueError(
                    "MONGODB_URI not configured. "
                    "Get your connection string from https://cloud.mongodb.com/"
                )
            
            # Connect to MongoDB
            self._client = AsyncIOMotorClient(uri)
            
            # Get database
            db_name = os.environ.get("MONGODB_DATABASE", "haven")
            self._db = self._client[db_name]
            
            # Get/create collection
            collection_name = config.vector_store.collection_name or "code_embeddings"
            self._collection = self._db[collection_name]
            
            # Create indexes for efficient querying
            await self._ensure_indexes()
            
            self._initialized = True
            print(f"[MongoDB] Connected to {db_name}.{collection_name}")
            
        except ImportError:
            raise ImportError(
                "motor package not installed. "
                "Run: pip install motor pymongo"
            )
        
        return self._collection
    
    async def _ensure_indexes(self):
        """Create necessary indexes for efficient queries."""
        if self._collection is None:
            return
            
        try:
            # Index on repo_id for fast filtering
            await self._collection.create_index("repo_id")
            
            # Text index on content for hybrid search
            await self._collection.create_index(
                [("content", "text"), ("file_path", "text")],
                name="text_search_index"
            )
        except Exception as e:
            # Indexes might already exist
            print(f"[MongoDB] Index creation note: {e}")
    
    async def upsert(self, items: List[MongoVectorItem]) -> int:
        """
        Insert or update vectors. Uses upsert for idempotency.
        
        Args:
            items: List of vector items to store
            
        Returns:
            Count of upserted documents
        """
        if not items:
            return 0
            
        collection = await self._get_collection()
        
        from pymongo import UpdateOne
        
        operations = []
        for item in items:
            # Handle both MongoVectorItem and generic VectorItem from core
            # VectorItem stores attributes in a 'metadata' dict and uses 'vector' for embeddings
            repo_id = getattr(item, 'repo_id', item.metadata.get('repo_id'))
            file_id = getattr(item, 'file_id', item.metadata.get('file_id', ""))
            file_path = getattr(item, 'file_path', item.metadata.get('file_path', ""))
            content = getattr(item, 'content', item.metadata.get('content', ""))
            start_line = getattr(item, 'start_line', item.metadata.get('start_line', 0))
            end_line = getattr(item, 'end_line', item.metadata.get('end_line', 0))
            embedding = getattr(item, 'embedding', getattr(item, 'vector', None))
            
            if repo_id is None:
                raise ValueError(f"Vector item {item.id} missing repo_id")
            if embedding is None:
                raise ValueError(f"Vector item {item.id} missing embedding/vector")

            doc = {
                "_id": item.id,
                "repo_id": repo_id,
                "file_id": file_id,
                "file_path": file_path,
                "content": content,
                "start_line": start_line,
                "end_line": end_line,
                "embedding": embedding,
                "metadata": item.metadata
            }
            operations.append(
                UpdateOne({"_id": item.id}, {"$set": doc}, upsert=True)
            )
        
        result = await collection.bulk_write(operations)
        return result.upserted_count + result.modified_count
    
    async def query(
        self,
        vector: List[float],
        top_k: int = 10,
        filter: Optional[dict] = None
    ) -> List[MongoVectorResult]:
        """
        Semantic similarity search using Atlas Vector Search.
        
        Args:
            vector: Query embedding vector
            top_k: Number of results to return
            filter: Optional filter (e.g., {"repo_id": "abc"})
            
        Returns:
            List of similar items with scores
        """
        collection = await self._get_collection()
        
        # Build vector search aggregation pipeline
        # NOTE: For MongoDB Atlas Vector Search, putting the filter INSIDE the $vectorSearch 
        # stage is much more efficient and reliable for multi-repo search.
        vector_search_config = {
            "index": "vector_index",
            "path": "embedding",
            "queryVector": vector,
            "numCandidates": top_k * 10,
            "limit": top_k
        }
        
        # Add filter to vector search if provided
        if filter:
            vector_search_config["filter"] = filter
            
        pipeline = [{"$vectorSearch": vector_search_config}]
        
        # Project fields and add score
        pipeline.append({
            "$project": {
                "_id": 1,
                "repo_id": 1,
                "file_id": 1,
                "file_path": 1,
                "content": 1,
                "start_line": 1,
                "end_line": 1,
                "metadata": 1,
                "score": {"$meta": "vectorSearchScore"}
            }
        })
        
        results = []
        try:
            async for doc in collection.aggregate(pipeline):
                results.append(MongoVectorResult(
                    id=str(doc["_id"]),
                    score=doc.get("score", 0),
                    content=doc.get("content", ""),
                    file_path=doc.get("file_path", ""),
                    file_id=doc.get("file_id", ""),
                    start_line=doc.get("start_line", 0),
                    end_line=doc.get("end_line", 0),
                    metadata=doc.get("metadata", {})
                ))
            
            # If we got 0 results from vector search but we have a filter, 
            # maybe the index isn't ready or filter failed. Try fallback.
            if not results and filter:
                print(f"[MongoDB] Vector search returned 0 results, trying fallback for repo: {filter.get('repo_id')}")
                results = await self._fallback_query(vector, top_k, filter)
                
        except Exception as e:
            print(f"[MongoDB] Vector search error: {e}")
            # Fallback to simple query if vector search fails
            results = await self._fallback_query(vector, top_k, filter)
        
        return results
    
    async def _fallback_query(
        self,
        vector: List[float],
        top_k: int,
        filter: Optional[dict]
    ) -> List[MongoVectorResult]:
        """Fallback query without vector search (for testing)."""
        collection = await self._get_collection()
        
        query = filter or {}
        results = []
        
        async for doc in collection.find(query).limit(top_k):
            results.append(MongoVectorResult(
                id=str(doc["_id"]),
                score=0.5,  # Default score for fallback
                content=doc.get("content", ""),
                file_path=doc.get("file_path", ""),
                file_id=doc.get("file_id", ""),
                start_line=doc.get("start_line", 0),
                end_line=doc.get("end_line", 0),
                metadata=doc.get("metadata", {})
            ))
        
        return results
    
    async def hybrid_search(
        self,
        query_text: str,
        vector: List[float],
        top_k: int = 10,
        repo_id: Optional[str] = None
    ) -> List[MongoVectorResult]:
        """
        Hybrid search combining keyword match + vector similarity.
        
        Uses MongoDB's text search for keyword matching and vector search
        for semantic similarity, then merges results.
        
        Args:
            query_text: Text query for keyword matching
            vector: Query embedding for semantic matching
            top_k: Number of results to return
            repo_id: Optional repository filter
            
        Returns:
            Merged, deduplicated results sorted by combined score
        """
        collection = await self._get_collection()
        
        filter_dict = {"repo_id": repo_id} if repo_id else None
        
        # Get vector search results
        vector_results = await self.query(
            vector, 
            top_k=top_k * 2,
            filter=filter_dict
        )
        
        # Get text search results
        text_filter = {"$text": {"$search": query_text}}
        if repo_id:
            text_filter["repo_id"] = repo_id
        
        text_results = []
        try:
            async for doc in collection.find(
                text_filter,
                {"score": {"$meta": "textScore"}}
            ).sort([("score", {"$meta": "textScore"})]).limit(top_k):
                text_results.append(MongoVectorResult(
                    id=str(doc["_id"]),
                    score=doc.get("score", 0.5) / 10,  # Normalize text score
                    content=doc.get("content", ""),
                    file_path=doc.get("file_path", ""),
                    file_id=doc.get("file_id", ""),
                    start_line=doc.get("start_line", 0),
                    end_line=doc.get("end_line", 0),
                    metadata=doc.get("metadata", {})
                ))
        except Exception as e:
            print(f"[MongoDB] Text search error: {e}")
        
        # Merge and deduplicate
        seen_ids = set()
        merged = []
        
        # Prioritize vector results, then add text results
        for result in vector_results + text_results:
            if result.id not in seen_ids:
                seen_ids.add(result.id)
                merged.append(result)
        
        # Sort by score descending
        merged.sort(key=lambda x: x.score, reverse=True)
        return merged[:top_k]
    
    async def delete_by_repo(self, repo_id: str) -> int:
        """
        Delete all vectors for a repository.
        
        Args:
            repo_id: Repository ID to delete
            
        Returns:
            Number of deleted documents
        """
        collection = await self._get_collection()
        result = await collection.delete_many({"repo_id": repo_id})
        print(f"[MongoDB] Deleted {result.deleted_count} vectors for repo {repo_id}")
        return result.deleted_count
    
    async def delete_by_filter(self, filter: dict) -> int:
        """
        Delete vectors matching filter.
        
        Args:
            filter: MongoDB filter dict
            
        Returns:
            Number of deleted documents
        """
        if not filter:
            return 0
        collection = await self._get_collection()
        result = await collection.delete_many(filter)
        return result.deleted_count
    
    async def count(self, repo_id: Optional[str] = None) -> int:
        """
        Get vector count, optionally filtered by repo.
        
        Args:
            repo_id: Optional repository filter
            
        Returns:
            Document count
        """
        collection = await self._get_collection()
        filter_dict = {"repo_id": repo_id} if repo_id else {}
        return await collection.count_documents(filter_dict)
    
    async def is_available(self) -> bool:
        """Check if MongoDB is configured and reachable."""
        try:
            uri = os.environ.get("MONGODB_URI", "")
            if not uri:
                return False
            
            from motor.motor_asyncio import AsyncIOMotorClient
            client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=5000)
            await client.admin.command('ping')
            return True
        except Exception:
            return False


# Singleton instance
mongodb_vector_store = MongoDBVectorStore()
