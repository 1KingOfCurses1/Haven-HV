"""
Configuration Management
========================

Central configuration hub for the entire AI Repo Tool application.

This module provides a unified configuration system using Pydantic's
BaseSettings for type-safe, environment-aware configuration. All other
modules import configuration from this central location.

Configuration Sources (in order of precedence):
    1. Environment variables
    2. .env file
    3. Default values

Configuration Sections:
    DatabaseConfig: SQLite database connection settings
    LLMConfig: Language model API settings (OpenAI, Anthropic, Gemini)
    EmbeddingConfig: Text embedding model settings
    VectorStoreConfig: Vector database settings (ChromaDB, Pinecone)
    GitConfig: Repository cloning and storage settings
    AnalysisConfig: Code analysis settings (languages, ignore patterns)

Usage:
    from core.config import config
    
    # Access configuration values
    db_url = config.database.url
    llm_model = config.llm.model
    
    # Get temp path for repositories
    from core.config import get_temp_repo_path
    path = get_temp_repo_path("repo-123")

Environment Variables:
    DATABASE_URL: SQLite connection string
    LLM_PROVIDER: openai, anthropic, or gemini
    LLM_API_KEY: API key for LLM provider
    LLM_MODEL: Model name (e.g., gpt-4-turbo-preview)
    EMBEDDING_PROVIDER: Embedding model provider
    EMBEDDING_API_KEY: API key for embeddings

Author: Shan Truong, Aryan Verma, Jerry Wu
Last Edited: 2026-01-17
"""

import os
from pathlib import Path
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class DatabaseConfig(BaseSettings):
    """MongoDB database configuration."""
    # Legacy SQLite URL (kept for backward compatibility, not used)
    url: str = Field(default="sqlite+aiosqlite:///./coderag.db")
    
    # MongoDB settings (primary database)
    mongodb_uri: str = Field(default="")
    mongodb_database: str = Field(default="haven")

    class Config:
        env_prefix = "DATABASE_"


class LLMConfig(BaseSettings):
    """LLM API configuration."""
    provider: str = Field(default="gemini")  # gemini, openai, or anthropic
    api_key: str = Field(default="")
    model: str = Field(default="gemini-2.0-flash")  # Default fast model
    long_context_model: str = Field(default="gemini-1.5-pro")  # 1M token context
    max_tokens: int = Field(default=4096)
    temperature: float = Field(default=0.7)
    enable_long_context: bool = Field(default=True)  # Enable full-repo analysis

    class Config:
        env_prefix = "LLM_"


class EmbeddingConfig(BaseSettings):
    """Embedding model configuration."""
    provider: str = Field(default="gemini")  # gemini or openai
    api_key: str = Field(default="")
    model: str = Field(default="models/text-embedding-004")
    dimensions: int = Field(default=768)

    class Config:
        env_prefix = "EMBEDDING_"


class VectorStoreConfig(BaseSettings):
    """Vector store configuration (ChromaDB local or MongoDB Atlas cloud)."""
    provider: str = Field(default="chroma")  # chroma, mongodb, or pinecone
    persist_directory: str = Field(default="./vector_store")
    collection_name: str = Field(default="code_embeddings")

    # Pinecone settings (optional)
    pinecone_api_key: str = Field(default="")
    pinecone_index: str = Field(default="")
    
    # MongoDB Atlas settings (for cloud deployment)
    mongodb_uri: str = Field(default="")  # mongodb+srv://user:pass@cluster.mongodb.net/
    mongodb_database: str = Field(default="haven")

    class Config:
        env_prefix = "VECTOR_"


class GitConfig(BaseSettings):
    """Git operations configuration."""
    temp_dir: str = Field(default="./temp_repos")
    max_repo_size_mb: int = Field(default=100)
    clone_timeout_seconds: int = Field(default=120)
    github_token: str = Field(default="")  # For private repos

    class Config:
        env_prefix = "GIT_"


class AnalysisConfig(BaseSettings):
    """Code analysis configuration."""
    supported_languages: list[str] = Field(
        default=["python", "typescript", "javascript", "java", "go", "rust", "c", "cpp"]
    )
    ignore_patterns: list[str] = Field(
        default=[
            ".git", ".svn", ".hg",
            "node_modules", "vendor", "venv", "__pycache__",
            ".env", ".env.local",
            "dist", "build", "out",
            ".next", ".nuxt",
        ]
    )
    ignore_extensions: list[str] = Field(
        default=[".pyc", ".pyo", ".class", ".log", ".lock"]
    )
    max_file_size_kb: int = Field(default=500)

    class Config:
        env_prefix = "ANALYSIS_"


class AuthConfig(BaseSettings):
    """Authentication configuration for GitHub OAuth."""
    github_client_id: str = Field(default="")
    github_client_secret: str = Field(default="")
    session_secret: str = Field(default="change-me-in-production")
    frontend_url: str = Field(default="http://localhost:5173")

    class Config:
        env_prefix = "AUTH_"


class AppConfig(BaseSettings):
    """Main application configuration."""
    debug: bool = Field(default=False)
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)

    # Sub-configurations
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    vector_store: VectorStoreConfig = Field(default_factory=VectorStoreConfig)
    git: GitConfig = Field(default_factory=GitConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # Allow extra env vars like GEMINI_API_KEY


def load_config() -> AppConfig:
    """Load configuration from environment and .env file."""
    import os
    
    # Try to load .env file if dotenv is available
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        # dotenv not installed, skip .env loading
        pass
    
    # Check for GEMINI_API_KEY and set LLM_API_KEY if not already set
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key and not os.environ.get("LLM_API_KEY"):
        os.environ["LLM_API_KEY"] = gemini_key
    
    # Also set EMBEDDING_API_KEY from GEMINI_API_KEY if not set
    if gemini_key and not os.environ.get("EMBEDDING_API_KEY"):
        os.environ["EMBEDDING_API_KEY"] = gemini_key
    
    # Map GITHUB_TOKEN to GIT_GITHUB_TOKEN for private repos
    github_token = os.environ.get("GITHUB_TOKEN")
    if github_token and not os.environ.get("GIT_GITHUB_TOKEN"):
        os.environ["GIT_GITHUB_TOKEN"] = github_token
    
    # Map OAuth credentials to AUTH_ prefixed variables
    # GitHub OAuth
    if os.environ.get("GITHUB_CLIENT_ID") and not os.environ.get("AUTH_GITHUB_CLIENT_ID"):
        os.environ["AUTH_GITHUB_CLIENT_ID"] = os.environ["GITHUB_CLIENT_ID"]
    if os.environ.get("GITHUB_CLIENT_SECRET") and not os.environ.get("AUTH_GITHUB_CLIENT_SECRET"):
        os.environ["AUTH_GITHUB_CLIENT_SECRET"] = os.environ["GITHUB_CLIENT_SECRET"]
    
    # Google OAuth (for future use - routes_auth_google.py reads directly from os.environ)
    # No mapping needed as routes_auth_google.py already uses os.environ.get("GOOGLE_CLIENT_ID")
    
    # Map MongoDB credentials to DATABASE_ prefixed variables
    if os.environ.get("MONGODB_URI") and not os.environ.get("DATABASE_MONGODB_URI"):
        os.environ["DATABASE_MONGODB_URI"] = os.environ["MONGODB_URI"]
    if os.environ.get("MONGODB_DATABASE") and not os.environ.get("DATABASE_MONGODB_DATABASE"):
        os.environ["DATABASE_MONGODB_DATABASE"] = os.environ["MONGODB_DATABASE"]
    
    return AppConfig()


# Singleton config instance
config = load_config()


def get_temp_repo_path(repo_id: str) -> Path:
    """Get the temporary path for a cloned repository."""
    base = Path(config.git.temp_dir)
    base.mkdir(parents=True, exist_ok=True)
    return base / repo_id


def get_database_path() -> Path:
    """Get the SQLite database file path."""
    # Extract path from SQLite URL
    url = config.database.url
    if ":///" in url:
        path = url.split(":///")[-1]
        return Path(path)
    return Path("./coderag.db")