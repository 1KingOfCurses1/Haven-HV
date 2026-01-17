"""
AI Repo Tool - FastAPI Application
===================================

Main API entry point for the AI Repo Tool.

This module sets up the FastAPI application, registers all route handlers,
configures middleware, and handles application lifecycle events.

ARCHITECTURE:
    api/main.py          - This file (app setup)
    api/routes_repo.py   - Repository CRUD endpoints
    api/routes_qa.py     - Question & Answer endpoints
    api/routes_refactor.py - Refactor planning endpoints
    api/routes_analysis.py - Graph & diagram endpoints

RUN:
    uvicorn api.main:app --reload

ENDPOINTS:
    GET  /              - Welcome page
    GET  /health        - Health check
    GET  /docs          - OpenAPI documentation
    
    # Repository Management
    POST   /api/repos              - Create repository
    GET    /api/repos              - List repositories
    GET    /api/repos/{id}         - Get repository
    GET    /api/repos/{id}/status  - Get processing status
    DELETE /api/repos/{id}         - Delete repository
    GET    /api/repos/{id}/structure - Get file tree
    
    # Question & Answer
    POST /api/repos/{id}/questions      - Ask question
    GET  /api/repos/{id}/questions      - Get Q&A history
    GET  /api/repos/{id}/questions/{qid} - Get specific Q&A
    
    # Refactor Planning
    POST /api/repos/{id}/refactor       - Generate refactor plan
    GET  /api/repos/{id}/refactor       - List refactor plans
    GET  /api/repos/{id}/refactor/{pid} - Get specific plan
    
    # Analysis & Diagrams
    GET /api/repos/{id}/graph   - Get dependency graph
    GET /api/repos/{id}/diagram - Get Mermaid diagram
    GET /api/repos/{id}/modules - Get detected modules

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# Import route modules
from api.routes_repo import router as repo_router
from api.routes_qa import router as qa_router
from api.routes_refactor import router as refactor_router
from api.routes_analysis import router as analysis_router
from api.routes_auth import router as auth_router
from api.routes_auth_local import router as auth_local_router
from api.routes_auth_google import router as auth_google_router
from api.routes_user import router as user_router
from api.routes_pr import router as pr_router
from api.routes_generate import router as generate_router
from api.routes_test import router as test_router
from api.routes_conversations import router as conversations_router
from api.routes_voice import router as voice_router
from api.security import setup_security, security_middleware


# =============================================================================
# Application Setup
# =============================================================================

app = FastAPI(
    title="AI Repo Tool",
    description="""
    🤖 Your AI Staff Engineer for GitHub repositories.
    
    Analyze repositories, ask questions about code, and generate refactor plans.
    
    ## Features
    
    - **Repository Analysis**: Clone and analyze GitHub repositories
    - **Q&A with Citations**: Ask questions and get answers with source code citations
    - **Refactor Planning**: Generate risk-scored refactor plans with PR breakdowns
    - **Dependency Graphs**: Visualize code dependencies with Mermaid diagrams
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_tags=[
        {"name": "repositories", "description": "Repository management operations"},
        {"name": "questions", "description": "Q&A about the codebase"},
        {"name": "refactor", "description": "Refactor planning and risk assessment"},
        {"name": "analysis", "description": "Dependency graphs and diagrams"},
        {"name": "auth", "description": "Authentication (GitHub, Google, username/password)"},
    ]
)


# =============================================================================
# Middleware
# =============================================================================

# DEBUG: Log all incoming requests to diagnose hang issue
@app.middleware("http")
async def debug_logging_middleware(request, call_next):
    import time
    start = time.time()
    print(f">>> REQUEST START: {request.method} {request.url.path}")
    try:
        response = await call_next(request)
        elapsed = time.time() - start
        print(f"<<< REQUEST END: {request.method} {request.url.path} - {response.status_code} ({elapsed:.2f}s)")
        return response
    except Exception as e:
        print(f"!!! REQUEST ERROR: {request.method} {request.url.path} - {e}")
        raise

# CORS for frontend
# IMPORTANT: When allow_credentials=True, allow_origins CANNOT be "*"
# The browser will reject the response with a CORS error that looks like NetworkError
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",      # Vite dev server
        "http://localhost:5174",      # Vite dev server (fallback port)
        "http://127.0.0.1:5173",      # Vite dev server (alternative)
        "http://127.0.0.1:5174",      # Vite dev server (alternative fallback)
        "http://localhost:8000",      # Same-origin (production)
        "http://127.0.0.1:8000",      # Same-origin (alternative)
        "http://0.0.0.0:8000",        # Docker/network access
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom Security Middleware - TEMPORARILY DISABLED for debugging
# @app.middleware("http")
# async def add_security(request, call_next):
#     return await security_middleware(request, call_next)

# Setup Rate Limiting
setup_security(app)


# =============================================================================
# Register Routers
# =============================================================================

app.include_router(repo_router, prefix="/api")
app.include_router(qa_router, prefix="/api")
app.include_router(refactor_router, prefix="/api")
app.include_router(analysis_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(auth_local_router, prefix="/api")
app.include_router(auth_google_router, prefix="/api")
app.include_router(user_router, prefix="/api")
app.include_router(pr_router, prefix="/api")
app.include_router(generate_router, prefix="/api")
app.include_router(test_router, prefix="/api")
app.include_router(conversations_router, prefix="/api")
app.include_router(voice_router, prefix="/api")


# =============================================================================
# Static File Serving (Frontend)
# =============================================================================

import os
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Get the directory where this file lives
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_BUILD_DIR = BASE_DIR / "frontend" / "dist"

# Mount static files if frontend build exists
if FRONTEND_BUILD_DIR.exists():
    # Mount static assets
    app.mount("/assets", StaticFiles(directory=FRONTEND_BUILD_DIR / "assets"), name="assets")
    
    # Catch-all route for SPA - must be after API routes
    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        """Serve the frontend SPA for any non-API route."""
        # Don't intercept API routes
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        
        # Don't intercept FastAPI built-in routes
        if full_path in ["docs", "redoc", "openapi.json", "health"]:
            raise HTTPException(status_code=404, detail="Not found")
        
        # Serve index.html for SPA routing
        index_file = FRONTEND_BUILD_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        raise HTTPException(status_code=404, detail="Frontend not built")


# =============================================================================
# Response Models
# =============================================================================

class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: str
    version: str


class WelcomeResponse(BaseModel):
    """Welcome page response."""
    message: str
    docs: str
    api: str
    health: str


# =============================================================================
# Core Endpoints
# =============================================================================

@app.get("/", response_model=WelcomeResponse, tags=["health"])
async def root():
    """Welcome page with API information."""
    return WelcomeResponse(
        message="🤖 Welcome to AI Repo Tool - Your AI Staff Engineer",
        docs="/docs",
        api="/api/repos",
        health="/health"
    )


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health_check():
    """
    Health check endpoint for Docker/Kubernetes.
    
    Returns current status, timestamp, and version.
    """
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        version="1.0.0"
    )


# =============================================================================
# Error Handlers
# =============================================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions with consistent format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle unexpected exceptions."""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "status_code": 500
        }
    )


# =============================================================================
# Lifecycle Events
# =============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    print("AI Repo Tool starting up...")
    
    # Initialize database
    try:
        from storage.db import init_db
        await init_db()
        print("[OK] Database initialized")
    except Exception as e:
        print(f"[WARN] Database initialization warning: {e}")
    
    print("API docs: http://localhost:8000/docs")
    print("API base: http://localhost:8000/api/repos")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    print("AI Repo Tool shutting down...")
    
    try:
        from storage.db import close_db
        await close_db()
        print("[OK] Database connections closed")
    except Exception:
        pass

