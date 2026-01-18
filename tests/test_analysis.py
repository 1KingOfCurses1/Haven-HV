"""
Extended test script to debug the FULL analysis pipeline.
Run this from the project root: python test_analysis.py
"""

import asyncio
import sys
import os
import tempfile

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Test URL
TEST_URL = "https://github.com/1KingOfCurses1/Wirefish"


async def run_all_from_runner():
    """Compatibility wrapper for run_all_tests.py"""
    await test_step_by_step()


async def test_step_by_step():
    print("=" * 60)
    print("FULL PIPELINE TEST")
    print("=" * 60)
    
    # Step 1: Test config
    
    print("\n1️⃣ Testing configuration...")
    try:
        from core.config import config
        print(f"   ✅ Config loaded")
        print(f"      API Key set: {'Yes' if config.llm.api_key else 'No'}")
    except Exception as e:
        print(f"   ❌ Config failed: {e}")
        return
    
    # Step 2: Test database
    print("\n2️⃣ Testing database...")
    try:
        from storage.db import init_db
        await init_db()
        print(f"   ✅ Database initialized")
    except Exception as e:
        print(f"   ❌ Database failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 3: Create repo record
    print("\n3️⃣ Creating repository record...")
    try:
        from storage.repo_store import create, get_by_url, delete
        from models.repository import RepositoryCreate
        
        existing = await get_by_url(TEST_URL)
        if existing:
            await delete(existing.id)
        
        repo = await create(RepositoryCreate(url=TEST_URL))
        print(f"   ✅ Created repo: {repo.id}")
    except Exception as e:
        print(f"   ❌ Repo creation failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 4: Clone repo
    print("\n4️⃣ Cloning repository...")
    try:
        from ingestion.git_service import clone, cleanup
        
        local_path = tempfile.mkdtemp(prefix=f"test_full_")
        await clone(TEST_URL, local_path)
        print(f"   ✅ Cloned to {local_path}")
    except Exception as e:
        print(f"   ❌ Clone failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 5: Scan files
    print("\n5️⃣ Scanning files...")
    try:
        from ingestion.file_scanner import scan as scan_files
        
        files = await scan_files(local_path, repo.id)
        print(f"   ✅ Scanned {len(files)} files")
    except Exception as e:
        print(f"   ❌ Scan failed: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 6: Parse files
    print("\n6️⃣ Parsing files...")
    all_imports = []
    try:
        from ingestion.parser import parse_file
        
        all_entities = []
        for file in files[:5]:  # Just test first 5 files
            result = await parse_file(file)
            all_entities.extend(result.entities)
            all_imports.extend(result.imports)
        print(f"   ✅ Parsed files, found {len(all_entities)} entities, {len(all_imports)} imports")
    except Exception as e:
        print(f"   ❌ Parsing failed: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 7: Save files to database
    print("\n7️⃣ Saving files to database...")
    try:
        from storage.file_store import create_files
        
        await create_files(files)
        print(f"   ✅ Saved {len(files)} files")
    except Exception as e:
        print(f"   ❌ File saving failed: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 8: Build dependency graph
    print("\n8️⃣ Building dependency graph...")
    try:
        from analysis.graph_builder import build as build_graph
        
        graph = build_graph(repo.id, files, all_imports)
        print(f"   ✅ Built graph: {len(graph.nodes)} nodes, {len(graph.edges)} edges")
    except Exception as e:
        print(f"   ❌ Graph building failed: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 9: Save graph
    print("\n9️⃣ Saving graph...")
    try:
        from storage.graph_store import save_graph
        
        await save_graph(graph)
        print(f"   ✅ Graph saved")
    except Exception as e:
        print(f"   ❌ Graph saving failed: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Step 10: Test embeddings (just one file)
    print("\n🔟 Testing embedding generation...")
    try:
        from ai.embedding_service import embedding_service
        
        # Just test one small file
        test_text = "def hello(): print('world')"
        embedding = await embedding_service.embed_text(test_text)
        print(f"   ✅ Generated embedding of dimension {len(embedding)}")
    except Exception as e:
        print(f"   ❌ Embedding failed: {e}")
        import traceback
        traceback.print_exc()
        cleanup(local_path)
        return
    
    # Cleanup
    print("\n🧹 Cleaning up...")
    cleanup(local_path)
    
    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED!")
    print("=" * 60)
    

if __name__ == "__main__":
    asyncio.run(test_step_by_step())
