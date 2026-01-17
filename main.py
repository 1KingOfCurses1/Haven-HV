#!/usr/bin/env python3
"""
AI Repo Tool - Main Entry Point
================================

Main application entry point for quick startup.

USAGE:
    python main.py [command]

COMMANDS:
    serve   - Start the API server (default)
    test    - Run the test suite

EXAMPLES:
    python main.py serve
    python main.py test

This file provides a simple CLI for common operations.
For full control, use run.py or uvicorn directly.

Authors: [Your Name], Jerry Wu, Aryan Verma, Shan Truong
Last Edited: 2026-01-13
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    """Main entry point."""
    # Import and run the full CLI
    from run import main as run_main
    run_main()


if __name__ == "__main__":
    main()