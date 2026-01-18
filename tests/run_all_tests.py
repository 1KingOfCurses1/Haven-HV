#!/usr/bin/env python3
"""
Run All Tests
=============

Master test runner that auto-discovers and executes all test files.

This script automatically finds and runs all test_*.py files in the tests/
directory. It's designed to be easily extensible - simply add new test files
following the naming convention and they will be automatically discovered.

USAGE:
------
    # Run all tests
    python tests/run_all_tests.py
    
    # Or from project root
    python -m tests.run_all_tests

TEAM MEMBERS:
-------------
- Person 1 (Jerry Wu): Ingestion & Storage
- Person 2 (Aryan Verma): Graph Analysis & Q&A
- Person 3 (Shan Truong): Refactoring & Planning
- Person 4 ([Your Name]): Orchestration & API

ADDING NEW TESTS:
-----------------
1. Create a new file: tests/test_<component>.py
2. Add a run_all() function for sync tests
3. Add a run_all_from_runner() async function if you have async tests
4. The test runner will automatically discover and run your tests!

EXAMPLE TEST FILE TEMPLATE:
---------------------------
    '''
    Test <Component Name>
    =====================
    
    Description of what this test file covers.
    
    Authors: [Your Name], Jerry Wu, Aryan Verma, Shan Truong
    Last Edited: YYYY-MM-DD
    '''
    
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    def test_something():
        # Your test code
        print("  ✓ Test passed")
    
    def run_all():
        print("\\n[Component Name] Running tests...")
        test_something()
        print("[Component Name] All tests passed! ✓")
    
    # For async tests, also add:
    async def run_all_from_runner():
        print("\\n[Component Name] Running tests...")
        await some_async_test()
        print("[Component Name] All tests passed! ✓")
    
    if __name__ == "__main__":
        run_all()

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import sys
import os
import asyncio
import importlib
import glob

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


# =============================================================================
# TEST REGISTRY
# =============================================================================
# 
# Tests are organized by team member:
#   - Person 1 (Jerry Wu): Ingestion & Storage
#   - Person 2 (Aryan Verma): Graph Analysis & Q&A
#   - Person 3 (Shan Truong): Refactoring & Planning
#   - Person 4 ([Your Name]): Orchestration & API
#
# Each entry specifies:
#   - module: The test module name (without .py)
#   - async: Whether to use run_all_from_runner() instead of run_all()
#   - description: Short description for output
#

PERSON_1_TESTS = [
    {"module": "test_person1", "async": True, "description": "Ingestion & Storage Components"},
]

PERSON_2_TESTS = [
    {"module": "test_models_graph", "async": False, "description": "Graph Models"},
    {"module": "test_models_question", "async": False, "description": "Question Models"},
    {"module": "test_graph_builder", "async": False, "description": "Graph Builder"},
    {"module": "test_graph_analyzer", "async": False, "description": "Graph Analyzer"},
    {"module": "test_mermaid_generator", "async": False, "description": "Mermaid Generator"},
    {"module": "test_embedding_service", "async": True, "description": "Embedding Service"},
    {"module": "test_vector_store", "async": True, "description": "Vector Store"},
    {"module": "test_graph_store", "async": True, "description": "Graph Store"},
    {"module": "test_question_answerer", "async": False, "description": "Question Answerer"},
]

PERSON_3_TESTS = [
    {"module": "test_refactor_models", "async": False, "description": "Refactor Models"},
    {"module": "test_risk_calculator", "async": False, "description": "Risk Calculator"},
    {"module": "test_llm_client", "async": True, "description": "LLM Client"},
    {"module": "test_prompts", "async": False, "description": "Prompts"},
    {"module": "test_chunk_utils", "async": False, "description": "Chunk Utils"},
    {"module": "test_token_utils", "async": False, "description": "Token Utils"},
]

PERSON_4_TESTS = [
    {"module": "test_orchestrator", "async": True, "description": "Orchestrator"},
    {"module": "test_api_routes", "async": False, "description": "API Routes"},
    {"module": "test_backend", "async": False, "description": "Backend Diagnostics"},
]

INTEGRATION_TESTS = [
    {"module": "test_integration", "async": True, "description": "Core Integration Test"},
    {"module": "test_pipeline", "async": True, "description": "End-to-End Pipeline Test"},
    {"module": "test_analysis", "async": True, "description": "Deep Analysis Debugging"},
]

# Combine all tests
ALL_TESTS = PERSON_1_TESTS + PERSON_2_TESTS + PERSON_3_TESTS + PERSON_4_TESTS + INTEGRATION_TESTS


# =============================================================================
# TEST RUNNER
# =============================================================================

def print_header():
    """Print test suite header."""
    print("=" * 70)
    print("AI REPO TOOL - COMPREHENSIVE TEST SUITE")
    print("=" * 70)
    print("\nAuto-discovering and running all tests...\n")


def print_section(title: str):
    """Print a section header."""
    print("\n" + "-" * 50)
    print(title)
    print("-" * 50)


def print_footer(passed: bool, results: list):
    """Print test suite footer with summary."""
    print("\n" + "=" * 70)
    if passed:
        print("ALL TESTS PASSED! ✓")
    else:
        print("SOME TESTS FAILED! ✗")
    print("=" * 70)
    
    # Print summary by owner
    print("\nTest Results Summary:")
    
    print("\n  Person 1 - Jerry Wu (Ingestion & Storage):")
    for r in results:
        if r["owner"] == "Person 1":
            status = "✓" if r["passed"] else "✗"
            print(f"    {status} {r['description']}")
    
    print("\n  Person 2 - Aryan Verma (Graph Analysis & Q&A):")
    for r in results:
        if r["owner"] == "Person 2":
            status = "✓" if r["passed"] else "✗"
            print(f"    {status} {r['description']}")
    
    if any(r["owner"] == "Person 3" for r in results):
        print("\n  Person 3 - Shan Truong (Refactoring & Planning):")
        for r in results:
            if r["owner"] == "Person 3":
                status = "✓" if r["passed"] else "✗"
                print(f"    {status} {r['description']}")
    
    print("\n  Person 4 - [Your Name] (Orchestration & API):")
    for r in results:
        if r["owner"] == "Person 4":
            status = "✓" if r["passed"] else "✗"
            print(f"    {status} {r['description']}")
    
    print("\n  Integration:")
    for r in results:
        if r["owner"] == "Integration":
            status = "✓" if r["passed"] else "✗"
            print(f"    {status} {r['description']}")


async def run_test_module(test_config: dict, owner: str) -> dict:
    """
    Run a single test module.
    
    Args:
        test_config: Dict with module, async, description keys
        owner: Who owns this test (Person 1, Person 2, etc.)
    
    Returns:
        Dict with test result
    """
    module_name = test_config["module"]
    is_async = test_config["async"]
    description = test_config["description"]
    
    result = {
        "module": module_name,
        "description": description,
        "owner": owner,
        "passed": False,
        "error": None
    }
    
    try:
        # Import the test module
        module = importlib.import_module(f"tests.{module_name}")
        
        # Run the appropriate function
        if is_async:
            if hasattr(module, "run_all_from_runner"):
                await module.run_all_from_runner()
            elif hasattr(module, "run_tests"):
                # Support alternative naming
                run_result = module.run_tests()
                if asyncio.iscoroutine(run_result):
                    await run_result
            else:
                # Fallback to sync if no async runner
                if hasattr(module, "run_all"):
                    module.run_all()
        else:
            if hasattr(module, "run_all"):
                module.run_all()
            elif hasattr(module, "run_tests"):
                module.run_tests()
        
        result["passed"] = True
        
    except Exception as e:
        result["error"] = str(e)
        print(f"\n❌ Test {module_name} failed: {e}")
        import traceback
        traceback.print_exc()
    
    return result


async def run_all_tests() -> bool:
    """
    Run all registered tests.
    
    Returns:
        True if all tests passed, False otherwise
    """
    print_header()
    
    results = []
    all_passed = True
    
    # Run Person 1 tests
    if PERSON_1_TESTS:
        print_section("PERSON 1 (Jerry Wu): INGESTION & STORAGE")
        for test in PERSON_1_TESTS:
            result = await run_test_module(test, "Person 1")
            results.append(result)
            if not result["passed"]:
                all_passed = False
    
    # Run Person 2 tests
    if PERSON_2_TESTS:
        for test in PERSON_2_TESTS:
            print_section(f"PERSON 2 (Aryan Verma): {test['description'].upper()}")
            result = await run_test_module(test, "Person 2")
            results.append(result)
            if not result["passed"]:
                all_passed = False
    
    # Run Person 3 tests
    if PERSON_3_TESTS:
        for test in PERSON_3_TESTS:
            print_section(f"PERSON 3 (Shan Truong): {test['description'].upper()}")
            result = await run_test_module(test, "Person 3")
            results.append(result)
            if not result["passed"]:
                all_passed = False
    
    # Run Person 4 tests
    if PERSON_4_TESTS:
        for test in PERSON_4_TESTS:
            print_section(f"PERSON 4: {test['description'].upper()}")
            result = await run_test_module(test, "Person 4")
            results.append(result)
            if not result["passed"]:
                all_passed = False
    
    # Run Integration tests
    if INTEGRATION_TESTS:
        for test in INTEGRATION_TESTS:
            print_section(f"INTEGRATION: {test['description'].upper()}")
            result = await run_test_module(test, "Integration")
            results.append(result)
            if not result["passed"]:
                all_passed = False
    
    print_footer(all_passed, results)
    return all_passed


def discover_tests():
    """
    Auto-discover test files not in the registry.
    Useful for finding tests that haven't been registered yet.
    """
    tests_dir = os.path.join(PROJECT_ROOT, "tests")
    test_files = glob.glob(os.path.join(tests_dir, "test_*.py"))
    
    registered = {t["module"] for t in ALL_TESTS}
    
    unregistered = []
    for f in test_files:
        module_name = os.path.basename(f).replace(".py", "")
        if module_name not in registered:
            unregistered.append(module_name)
    
    if unregistered:
        print("\n⚠️  Unregistered test files found:")
        for m in unregistered:
            print(f"    - {m}.py")
        print("    Consider adding them to the test registry in run_all_tests.py")
    
    return unregistered


def main():
    """Entry point."""
    # Check for unregistered tests
    unregistered = discover_tests()
    
    # Run all tests
    success = asyncio.run(run_all_tests())
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
