"""
FastAPI Server
==============

Server initialization and configuration module.

This module re-exports the main FastAPI application for different
deployment scenarios:

USAGE:
    # Development
    uvicorn api.server:app --reload
    
    # Production
    uvicorn api.server:app --host 0.0.0.0 --port 8000 --workers 4
    
    # With gunicorn
    gunicorn api.server:app -w 4 -k uvicorn.workers.UvicornWorker

This file simply re-exports the app from main.py for convenience.
All actual configuration is in api/main.py.

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from api.main import app


__all__ = ["app"]