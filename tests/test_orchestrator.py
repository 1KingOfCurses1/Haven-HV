"""
Test Orchestrator
=================

Unit tests for the main orchestrator module.

Tests the central coordination logic including:
- Repository processing pipeline
- Q&A orchestration
- Refactor plan generation
- Graph and diagram access

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestOrchestrator:
    """Tests for the Orchestrator class."""
    
    def __init__(self):
        self.passed = 0
        self.failed = 0
    
    def assert_true(self, condition, message):
        if condition:
            self.passed += 1
            print(f"  ✓ {message}")
        else:
            self.failed += 1
            print(f"  ✗ {message}")
    
    def assert_equal(self, actual, expected, message):
        if actual == expected:
            self.passed += 1
            print(f"  ✓ {message}")
        else:
            self.failed += 1
            print(f"  ✗ {message} (expected {expected}, got {actual})")
    
    def assert_not_none(self, value, message):
        if value is not None:
            self.passed += 1
            print(f"  ✓ {message}")
        else:
            self.failed += 1
            print(f"  ✗ {message} (got None)")
    
    async def test_orchestrator_initialization(self):
        """Test that orchestrator initializes correctly."""
        print("\n[Test: Orchestrator Initialization]")
        
        from core.orchestrator import Orchestrator
        
        orch = Orchestrator()
        self.assert_true(orch is not None, "Orchestrator created")
        self.assert_equal(orch._initialized, False, "Initially not initialized")
    
    async def test_singleton_instance(self):
        """Test that singleton instance is available."""
        print("\n[Test: Singleton Instance]")
        
        from core.orchestrator import orchestrator
        
        self.assert_not_none(orchestrator, "Singleton instance exists")
    
    async def test_ensure_initialized(self):
        """Test lazy initialization."""
        print("\n[Test: Lazy Initialization]")
        
        from core.orchestrator import Orchestrator
        
        orch = Orchestrator()
        await orch._ensure_initialized()
        self.assert_true(orch._initialized, "Orchestrator initialized after _ensure_initialized()")
    
    async def test_get_repository_not_found(self):
        """Test getting a non-existent repository."""
        print("\n[Test: Get Repository Not Found]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        repo = await orchestrator.get_repository("non-existent-id")
        self.assert_true(repo is None, "Returns None for non-existent repo")
    
    async def test_get_repository_status_not_found(self):
        """Test getting status for non-existent repository."""
        print("\n[Test: Get Status Not Found]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        status = await orchestrator.get_repository_status("non-existent-id")
        self.assert_true(status is None, "Returns None for non-existent repo status")
    
    async def test_list_repositories_empty(self):
        """Test listing repositories when empty."""
        print("\n[Test: List Repositories Empty]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        repos = await orchestrator.list_repositories()
        self.assert_true(isinstance(repos, list), "Returns a list")
    
    async def test_get_dependency_graph_not_found(self):
        """Test getting graph for non-existent repository."""
        print("\n[Test: Get Graph Not Found]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        graph = await orchestrator.get_dependency_graph("non-existent-id")
        self.assert_true(graph is None, "Returns None for non-existent graph")
    
    async def test_get_mermaid_diagram_not_found(self):
        """Test getting diagram for non-existent repository."""
        print("\n[Test: Get Diagram Not Found]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        diagram = await orchestrator.get_mermaid_diagram("non-existent-id")
        self.assert_true(diagram is None, "Returns None for non-existent diagram")
    
    async def test_get_file_structure_not_found(self):
        """Test getting file structure for non-existent repository."""
        print("\n[Test: Get File Structure Not Found]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        structure = await orchestrator.get_file_structure("non-existent-id")
        self.assert_true(structure is None, "Returns None for non-existent structure")
    
    async def test_answer_question_repo_not_found(self):
        """Test answering question for non-existent repository."""
        print("\n[Test: Answer Question - Repo Not Found]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        
        try:
            await orchestrator.answer_question("non-existent-id", "Test question?")
            self.failed += 1
            print("  ✗ Should raise ValueError")
        except ValueError as e:
            self.assert_true("not found" in str(e).lower(), "Raises ValueError for non-existent repo")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Wrong exception type: {type(e)}")
    
    async def test_generate_refactor_plan_repo_not_found(self):
        """Test generating refactor plan for non-existent repository."""
        print("\n[Test: Generate Refactor - Repo Not Found]")
        
        from core.orchestrator import orchestrator
        
        await orchestrator._ensure_initialized()
        
        try:
            await orchestrator.generate_refactor_plan("non-existent-id", "Extract module")
            self.failed += 1
            print("  ✗ Should raise ValueError")
        except ValueError as e:
            self.assert_true("not found" in str(e).lower(), "Raises ValueError for non-existent repo")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Wrong exception type: {type(e)}")


async def run_tests():
    """Run all orchestrator tests."""
    print("\n" + "=" * 60)
    print("ORCHESTRATOR TESTS")
    print("=" * 60)
    
    tester = TestOrchestrator()
    
    await tester.test_orchestrator_initialization()
    await tester.test_singleton_instance()
    await tester.test_ensure_initialized()
    await tester.test_get_repository_not_found()
    await tester.test_get_repository_status_not_found()
    await tester.test_list_repositories_empty()
    await tester.test_get_dependency_graph_not_found()
    await tester.test_get_mermaid_diagram_not_found()
    await tester.test_get_file_structure_not_found()
    await tester.test_answer_question_repo_not_found()
    await tester.test_generate_refactor_plan_repo_not_found()
    
    print("\n" + "-" * 60)
    print(f"Results: {tester.passed} passed, {tester.failed} failed")
    print("-" * 60)
    
    return tester.failed == 0


if __name__ == "__main__":
    success = asyncio.run(run_tests())
    sys.exit(0 if success else 1)
