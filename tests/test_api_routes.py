"""
Test API Routes
===============

Unit tests for all API route modules.

Tests the API endpoints including:
- Repository routes (CRUD operations)
- Q&A routes (asking questions)
- Refactor routes (generating plans)
- Analysis routes (graphs and diagrams)

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestAPIRoutes:
    """Tests for API route modules."""
    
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
    
    def assert_not_none(self, value, message):
        if value is not None:
            self.passed += 1
            print(f"  ✓ {message}")
        else:
            self.failed += 1
            print(f"  ✗ {message} (got None)")
    
    def test_routes_repo_import(self):
        """Test that routes_repo can be imported."""
        print("\n[Test: Import routes_repo]")
        
        try:
            from api.routes_repo import router
            self.assert_not_none(router, "routes_repo router imported")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Import failed: {e}")
    
    def test_routes_qa_import(self):
        """Test that routes_qa can be imported."""
        print("\n[Test: Import routes_qa]")
        
        try:
            from api.routes_qa import router
            self.assert_not_none(router, "routes_qa router imported")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Import failed: {e}")
    
    def test_routes_refactor_import(self):
        """Test that routes_refactor can be imported."""
        print("\n[Test: Import routes_refactor]")
        
        try:
            from api.routes_refactor import router
            self.assert_not_none(router, "routes_refactor router imported")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Import failed: {e}")
    
    def test_routes_analysis_import(self):
        """Test that routes_analysis can be imported."""
        print("\n[Test: Import routes_analysis]")
        
        try:
            from api.routes_analysis import router
            self.assert_not_none(router, "routes_analysis router imported")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Import failed: {e}")
    
    def test_main_app_import(self):
        """Test that main app can be imported."""
        print("\n[Test: Import main app]")
        
        try:
            from api.main import app
            self.assert_not_none(app, "FastAPI app imported")
            self.assert_true(app.title == "AI Repo Tool", "App title is correct")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Import failed: {e}")
    
    def test_repo_request_model(self):
        """Test CreateRepoRequest model validation."""
        print("\n[Test: CreateRepoRequest Model]")
        
        from api.routes_repo import CreateRepoRequest
        
        # Valid request
        try:
            req = CreateRepoRequest(url="https://github.com/user/repo")
            self.assert_true(req.url == "https://github.com/user/repo", "Valid URL accepted")
            self.assert_true(req.branch is None, "Branch defaults to None")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Valid request failed: {e}")
        
        # Request with branch
        try:
            req = CreateRepoRequest(url="https://github.com/user/repo", branch="develop")
            self.assert_true(req.branch == "develop", "Branch field works")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Request with branch failed: {e}")
    
    def test_question_request_model(self):
        """Test AskQuestionRequest model validation."""
        print("\n[Test: AskQuestionRequest Model]")
        
        from api.routes_qa import AskQuestionRequest
        
        # Valid request
        try:
            req = AskQuestionRequest(question="Where is authentication handled?")
            self.assert_true(len(req.question) > 0, "Valid question accepted")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Valid request failed: {e}")
    
    def test_refactor_request_model(self):
        """Test RefactorRequest model validation."""
        print("\n[Test: RefactorRequest Model]")
        
        from api.routes_refactor import RefactorRequest
        
        # Valid request
        try:
            req = RefactorRequest(request="Extract authentication into a separate module")
            self.assert_true(len(req.request) > 0, "Valid refactor request accepted")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ Valid request failed: {e}")
    
    def test_response_models(self):
        """Test response model creation."""
        print("\n[Test: Response Models]")
        
        from api.routes_repo import RepoResponse, StatusResponse
        from api.routes_qa import AnswerResponse, CitationResponse
        from api.routes_analysis import GraphResponse, DiagramResponse
        
        # RepoResponse
        try:
            resp = RepoResponse(
                id="test-id",
                name="test-repo",
                url="https://github.com/user/repo",
                status="ready",
                created_at="2026-01-13T00:00:00Z"
            )
            self.assert_true(resp.id == "test-id", "RepoResponse works")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ RepoResponse failed: {e}")
        
        # StatusResponse
        try:
            resp = StatusResponse(status="analyzing", progress=75, message="Building graph...")
            self.assert_true(resp.progress == 75, "StatusResponse works")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ StatusResponse failed: {e}")
        
        # DiagramResponse
        try:
            resp = DiagramResponse(mermaid="graph TD\n    A --> B", node_count=2, edge_count=1)
            self.assert_true(resp.edge_count == 1, "DiagramResponse works")
        except Exception as e:
            self.failed += 1
            print(f"  ✗ DiagramResponse failed: {e}")
    
    def test_app_routes_registered(self):
        """Test that all routes are registered in the app."""
        print("\n[Test: Routes Registered]")
        
        from api.main import app
        
        routes = [route.path for route in app.routes]
        
        # Check for key routes
        self.assert_true("/api/repos" in routes or any("/api/repos" in r for r in routes), 
                        "/api/repos route exists")
        self.assert_true("/" in routes, "Root route exists")
        self.assert_true("/health" in routes, "Health route exists")


def run_tests():
    """Run all API route tests."""
    print("\n" + "=" * 60)
    print("API ROUTES TESTS")
    print("=" * 60)
    
    tester = TestAPIRoutes()
    
    tester.test_routes_repo_import()
    tester.test_routes_qa_import()
    tester.test_routes_refactor_import()
    tester.test_routes_analysis_import()
    tester.test_main_app_import()
    tester.test_repo_request_model()
    tester.test_question_request_model()
    tester.test_refactor_request_model()
    tester.test_response_models()
    tester.test_app_routes_registered()
    
    print("\n" + "-" * 60)
    print(f"Results: {tester.passed} passed, {tester.failed} failed")
    print("-" * 60)
    
    return tester.failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
