#!/usr/bin/env python3
"""
Quick diagnostic script to check if the backend can start.
Run this from the project root: python tests/test_backend.py
"""

import sys
import os

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

def run_all():
    """Compatibility wrapper for run_all_tests.py"""
    run_checks()

def run_checks():
    print("=" * 50)
    print("Backend Diagnostic Test (MongoDB Edition)")
    print("=" * 50)
    
    # Step 1: Check if required packages are installed
    print("\n1. Checking required packages...")
    required = {
        "fastapi": "fastapi",
        "uvicorn": "uvicorn", 
        "pydantic": "pydantic",
        "pydantic_settings": "pydantic-settings",
        "pymongo": "pymongo",
        "motor": "motor",
        "google.generativeai": "google-generativeai",
    }
    
    import warnings
    warnings.filterwarnings("ignore")  # Suppress deprecation warnings
    
    missing = []
    for import_name, pip_name in required.items():
        try:
            __import__(import_name)
            print(f"   ✅ {pip_name}")
        except ImportError:
            print(f"   ❌ {pip_name} - NOT INSTALLED")
            missing.append(pip_name)
    
    if missing:
        print(f"\n⚠️ Missing packages: {missing}")
        print("Run: pip install -r requirements.txt")
    
    # Step 2: Check .env file
    print("\n2. Checking .env file...")
    if os.path.exists(".env"):
        print("   ✅ .env file exists")
        with open(".env", "r") as f:
            content = f.read()
            # Check for API Keys
            if "GEMINI_API_KEY" in content:
                print("   ✅ GEMINI_API_KEY found")
            else:
                print("   ❌ GEMINI_API_KEY not found in .env")
            
            # Check for MongoDB
            if "MONGODB_URI" in content:
                print("   ✅ MONGODB_URI found")
            else:
                print("   ❌ MONGODB_URI not found in .env")
    else:
        print("   ❌ .env file does not exist")
    
    # Step 3: Try to load config
    print("\n3. Loading configuration...")
    try:
        from core.config import config
        print(f"   ✅ Config loaded")
        print(f"      LLM Provider: {config.llm.provider}")
        print(f"      Database: MongoDB")
    except Exception as e:
        print(f"   ❌ Config failed: {e}")
    
    # Step 4: Try to import the main app
    print("\n4. Loading FastAPI app...")
    try:
        from api.main import app
        print("   ✅ FastAPI app loaded successfully")
    except Exception as e:
        print(f"   ❌ App failed to load: {e}")
    
    # Step 5: Test database connectivity
    print("\n5. Testing MongoDB connectivity...")
    try:
        import asyncio
        from storage.mongodb import is_mongodb_available
        
        async def check_mongo():
            if await is_mongodb_available():
                print("   ✅ MongoDB is reachable")
            else:
                print("   ❌ MongoDB is NOT reachable. Check your MONGODB_URI.")
        
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                print("   ⚠️ Event loop is already running, skipping live connection test")
            else:
                loop.run_until_complete(check_mongo())
        except RuntimeError:
            asyncio.run(check_mongo())
            
    except Exception as e:
        print(f"   ❌ Database check failed: {e}")
    
    print("\n" + "=" * 50)
    if not missing:
        print("✅ Core environment checks passed!")
        print("Run: py run.py serve")
    else:
        print("⚠️ Install missing packages first:")
        print(f"   pip install {' '.join(missing)}")
    print("=" * 50)

if __name__ == "__main__":
    run_checks()
    sys.exit(0)
