"""
Simple test script for full pipeline - Windows compatible (no emojis).
"""

import asyncio
import sys
import os
import tempfile

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

TEST_URL = "https://github.com/1KingOfCurses1/Wirefish"


async def run_all_from_runner():
    """Compatibility wrapper for run_all_tests.py"""
    await test()


async def test():
    print("=" * 60)
    print("FULL PIPELINE TEST")
    print("=" * 60)
    
    # Step 1: Config
    print("\n[1] Testing configuration...")
    try:
        from core.config import config
        print("   [OK] Config loaded, API Key:", "Yes" if config.llm.api_key else "No")
    except Exception as e:
        print(f"   [FAIL] Config: {e}")
        return
    
    # Step 2: Database
    print("\n[2] Testing database...")
    try:
        from storage.db import init_db
        await init_db()
        print("   [OK] Database initialized")
    except Exception as e:
        print(f"   [FAIL] Database: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 3: Create repo
    print("\n[3] Creating repository record...")
    try:
        from storage.repo_store import create, get_by_url, delete
        from models.repository import RepositoryCreate
        
        existing = await get_by_url(TEST_URL)
        if existing:
            await delete(existing.id)
        
        repo = await create(RepositoryCreate(url=TEST_URL))
        print(f"   [OK] Created repo: {repo.id}")
    except Exception as e:
        print(f"   [FAIL] Repo creation: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 4: Clone
    print("\n[4] Cloning repository...")
    try:
        from ingestion.git_service import clone, cleanup
        
        local_path = tempfile.mkdtemp(prefix=f"test_full_")
        await clone(TEST_URL, local_path)
        print(f"   [OK] Cloned to {local_path}")
    except Exception as e:
        print(f"   [FAIL] Clone: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 5: Scan files
    print("\n[5] Scanning files...")
    try:
        from ingestion.file_scanner import scan as scan_files
        
        files = await scan_files(local_path, repo.id)
        print(f"   [OK] Scanned {len(files)} files")
    except Exception as e:
        print(f"   [FAIL] Scan: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 6: Parse
    print("\n[6] Parsing files...")
    all_imports = []
    try:
        from ingestion.parser import parse_file
        
        all_entities = []
        for file in files[:5]:
            result = await parse_file(file)
            all_entities.extend(result.entities)
            all_imports.extend(result.imports)
        print(f"   [OK] Parsed, found {len(all_entities)} entities, {len(all_imports)} imports")
    except Exception as e:
        print(f"   [FAIL] Parsing: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 7: Save files
    print("\n[7] Saving files to database...")
    try:
        from storage.file_store import create_files
        
        await create_files(files)
        print(f"   [OK] Saved {len(files)} files")
    except Exception as e:
        print(f"   [FAIL] File saving: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 8: Graph
    print("\n[8] Building dependency graph...")
    try:
        from analysis.graph_builder import build as build_graph
        
        graph = build_graph(repo.id, files, all_imports)
        print(f"   [OK] Built graph: {len(graph.nodes)} nodes, {len(graph.edges)} edges")
    except Exception as e:
        print(f"   [FAIL] Graph building: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 9: Save graph
    print("\n[9] Saving graph...")
    try:
        from storage.graph_store import save_graph
        
        await save_graph(graph)
        print("   [OK] Graph saved")
    except Exception as e:
        print(f"   [FAIL] Graph saving: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 10: Embeddings
    print("\n[10] Testing embeddings...")
    try:
        from ai.embedding_service import embedding_service
        
        embedding = await embedding_service.embed_text("def hello(): pass")
        print(f"   [OK] Generated embedding of dimension {len(embedding)}")
    except Exception as e:
        print(f"   [FAIL] Embedding: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 11: Language stats
    print("\n[11] Testing language stats...")
    try:
        from ingestion.file_scanner import get_language_stats
        
        stats = await get_language_stats(files)
        print(f"   [OK] Language stats: {list(stats.keys())}")
    except Exception as e:
        print(f"   [FAIL] Language stats: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Cleanup
    print("\n[12] Cleaning up...")
    cleanup(local_path)
    
    print("\n" + "=" * 60)
    print("ALL TESTS PASSED!")
    print("=" * 60)
    

if __name__ == "__main__":
    asyncio.run(test())
