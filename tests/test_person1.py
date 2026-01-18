"""
Test Person 1 Components
========================

Unit tests for Person 1 components (Ingestion & Storage).

Tests the following modules:
- models/repository.py: Repository data models
- models/file.py: File and entity data models
- core/config.py: Configuration management
- utils/path_utils.py: Import path resolution
- ingestion/file_scanner.py: File detection and hashing
- ingestion/parser.py: Code parsing and entity extraction
- storage/db.py: Database initialization
- storage/repo_store.py: Repository CRUD operations

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
import asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_models():
    """Test repository and file models."""
    from models.repository import Repository, RepoStatus, RepositoryCreate
    from models.file import FileNode, CodeEntity, EntityType

    repo = Repository(name="test-repo", url="https://github.com/test/repo")
    assert repo.name == "test-repo"
    print(f"  ✓ Repository model: {repo.name} (status: {repo.status})")

    file = FileNode(
        repo_id=repo.id,
        path="src/main.py",
        name="main.py",
        extension=".py",
        language="python"
    )
    assert file.path == "src/main.py"
    print(f"  ✓ FileNode model: {file.path}")


def test_config():
    """Test configuration loading."""
    from core.config import config
    
    # Check MongoDB settings instead of legacy URL
    assert config.database.mongodb_uri is not None
    print(f"  ✓ MongoDB URI: {config.database.mongodb_uri}")
    print(f"  ✓ Temp repo dir: {config.git.temp_dir}")


def test_path_utils():
    """Test path resolution utilities."""
    from utils.path_utils import resolve_import_path, is_relative_import

    result = resolve_import_path("./utils", "src/auth/login.ts")
    assert result is not None
    print(f"  ✓ resolve_import_path('./utils', 'src/auth/login.ts') = {result}")

    assert is_relative_import("./foo") == True
    assert is_relative_import("lodash") == False
    print(f"  ✓ is_relative_import('./foo') = {is_relative_import('./foo')}")
    print(f"  ✓ is_relative_import('lodash') = {is_relative_import('lodash')}")


def test_file_scanner():
    """Test file scanning utilities."""
    from ingestion.file_scanner import detect_language, calculate_hash, should_ignore

    assert detect_language("main.py") == "python"
    assert detect_language("app.tsx") == "typescript"
    print(f"  ✓ detect_language('main.py') = {detect_language('main.py')}")
    print(f"  ✓ detect_language('app.tsx') = {detect_language('app.tsx')}")
    
    hash_result = calculate_hash("hello")
    assert len(hash_result) > 0
    print(f"  ✓ calculate_hash('hello') = {hash_result[:16]}...")
    
    assert should_ignore(".git", ".git") == True
    assert should_ignore("src", "main.py") == False
    print(f"  ✓ should_ignore('.git', '.git') = {should_ignore('.git', '.git')}")
    print(f"  ✓ should_ignore('src', 'main.py') = {should_ignore('src', 'main.py')}")


async def test_parser():
    """Test code parsing."""
    from ingestion.parser import parse_file
    from models.file import FileNode

    test_code = '''
def hello_world(name: str, age: int = 25) -> str:
    """Say hello to someone."""
    return f"Hello, {name}! You are {age}."

class Greeter:
    """A greeter class."""
    def greet(self, name: str):
        return hello_world(name)
'''
    test_file = FileNode(
        repo_id="test",
        path="test.py",
        name="test.py",
        extension=".py",
        language="python",
        content=test_code
    )

    result = await parse_file(test_file)
    assert len(result.entities) >= 2
    print(f"  ✓ Parsed {len(result.entities)} entities:")
    for entity in result.entities:
        print(f"    - {entity.type.value}: {entity.name} (lines {entity.start_line}-{entity.end_line})")


async def test_database():
    """Test database operations (MongoDB)."""
    from storage.db import init_db, get_db
    import os
    
    # Skip live connection test if MONGODB_URI is not set
    if not os.environ.get("MONGODB_URI"):
        print("  ⚠ Skipping database connection test (MONGODB_URI not set)")
        return
        
    await init_db()
    print("  ✓ Database initialized")

    db = get_db()
    assert db is not None
    print("  ✓ Database instance acquired")


async def test_repo_store():
    """Test repository storage operations (MongoDB)."""
    from storage.repo_store import create, get_by_id, delete
    from models.repository import RepositoryCreate
    import os
    
    # Skip live connection test if MONGODB_URI is not set
    if not os.environ.get("MONGODB_URI"):
        print("  ⚠ Skipping repo store test (MONGODB_URI not set)")
        return

    repo_create = RepositoryCreate(url="https://github.com/test/demo" + str(id(RepositoryCreate)))
    created_repo = await create(repo_create)
    assert created_repo is not None
    print(f"  ✓ Created repo: {created_repo.id}")

    fetched = await get_by_id(created_repo.id)
    assert fetched is not None
    print(f"  ✓ Fetched repo: {fetched.name}")

    deleted = await delete(created_repo.id)
    assert deleted == True
    print(f"  ✓ Deleted repo: {deleted}")


async def run_all_async():
    """Run all async tests."""
    await test_parser()
    await test_database()
    await test_repo_store()


def run_all():
    """Run all Person 1 tests."""
    print("\n[Person 1 Components] Running tests...")
    print("\n  --- Models ---")
    test_models()
    print("\n  --- Config ---")
    test_config()
    print("\n  --- Path Utils ---")
    test_path_utils()
    print("\n  --- File Scanner ---")
    test_file_scanner()
    print("\n  --- Parser & Database ---")
    asyncio.run(run_all_async())
    print("\n[Person 1 Components] All steps verified! ✓")


async def run_all_from_runner():
    """Run all tests when called from another async context."""
    print("\n[Person 1 Components] Running tests...")
    test_models()
    test_config()
    test_path_utils()
    test_file_scanner()
    await test_parser()
    await test_database()
    await test_repo_store()
    print("\n[Person 1 Components] All tests passed! ✓")


if __name__ == "__main__":
    run_all()
