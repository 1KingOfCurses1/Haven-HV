"""
Integration Tests for Refactor Planner
======================================

These tests use REAL API calls for the full refactoring pipeline.
Will consume significant API tokens.

Run with: pytest tests/integration/ -m integration -v
Skip with: pytest tests/ -m "not integration"

Prerequisites:
- Set GEMINI_API_KEY environment variable (or LLM_API_KEY)
- Database initialized
- Vector store available
"""

import pytest
import os
import sys
import uuid

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reasoning.refactor_planner import RefactorPlanner, refactor_planner
from reasoning.risk_calculator import RiskCalculator, risk_calculator
from models.refactor import (
    RefactorPlan, RefactorOption, RiskScore, AffectedFile,
    ChangeType, PRPlan, ValidationStep
)
from models.graph import DependencyGraph, GraphNode, GraphEdge, NodeType, EdgeType


# Skip all tests if no API key is set
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY")),
        reason="GEMINI_API_KEY not set"
    )
]


class TestRefactorPlannerReal:
    """Integration tests for refactor planner with real LLM calls."""
    
    @pytest.fixture
    def planner(self):
        return RefactorPlanner()
    
    @pytest.fixture
    def sample_graph(self):
        """Create a sample dependency graph for testing."""
        return DependencyGraph(
            repo_id="test-repo",
            nodes=[
                GraphNode(id="n1", file_id="f1", label="auth/login.py", type=NodeType.FILE),
                GraphNode(id="n2", file_id="f2", label="auth/token.py", type=NodeType.FILE),
                GraphNode(id="n3", file_id="f3", label="api/routes.py", type=NodeType.FILE),
                GraphNode(id="n4", file_id="f4", label="utils/helpers.py", type=NodeType.FILE),
            ],
            edges=[
                GraphEdge(source_id="n3", target_id="n1", type=EdgeType.IMPORTS),
                GraphEdge(source_id="n1", target_id="n2", type=EdgeType.IMPORTS),
                GraphEdge(source_id="n3", target_id="n4", type=EdgeType.IMPORTS),
            ]
        )
    
    @pytest.mark.asyncio
    async def test_analyze_extract_request(self, planner):
        """Test analysis of an extract refactor request."""
        analysis = await planner.analyze_request(
            request="Extract the authentication logic from login.py into a separate auth_service.py module",
            repo_id="test-repo"
        )
        
        assert analysis.request != ""
        assert analysis.refactor_type in ["extract", "general"]
        assert "module" in analysis.scope or "file" in analysis.scope
    
    @pytest.mark.asyncio
    async def test_analyze_rename_request(self, planner):
        """Test analysis of a rename refactor request."""
        analysis = await planner.analyze_request(
            request="Rename the UserManager class to UserService throughout the codebase",
            repo_id="test-repo"
        )
        
        assert analysis.request != ""
        # Should detect rename pattern
        assert "UserManager" in analysis.keywords or "UserService" in analysis.keywords or analysis.refactor_type == "rename"
    
    @pytest.mark.asyncio
    async def test_generate_options_provides_multiple(self, planner):
        """Test that planner generates multiple options."""
        # Create mock affected files
        affected_files = [
            AffectedFile(file_path="auth/login.py", change_type=ChangeType.MODIFY),
            AffectedFile(file_path="auth/token.py", change_type=ChangeType.MODIFY),
        ]
        
        options = await planner.generate_options(
            request="Simplify the authentication flow",
            affected_files=affected_files,
            context=[],  # Empty for this test
            dependents=["api/routes.py"],
            dependencies=["utils/crypto.py"],
            repo_id="test-repo"
        )
        
        assert len(options) >= 1
        for option in options:
            assert isinstance(option, RefactorOption)
            assert option.title != ""
            assert 0 <= option.confidence <= 1
    
    @pytest.mark.asyncio
    async def test_options_include_pr_plans(self, planner):
        """Test that generated options include PR breakdown."""
        affected_files = [
            AffectedFile(file_path="src/auth.py", change_type=ChangeType.MODIFY, lines_affected=100),
            AffectedFile(file_path="src/user.py", change_type=ChangeType.MODIFY, lines_affected=50),
            AffectedFile(file_path="src/api.py", change_type=ChangeType.MODIFY, lines_affected=30),
        ]
        
        options = await planner.generate_options(
            request="Extract user management into separate module",
            affected_files=affected_files,
            context=[],
            dependents=[],
            dependencies=[],
            repo_id="test-repo"
        )
        
        # Generate PR plans for options
        for option in options:
            option.pr_plan = planner.generate_pr_plan(option)
            
            assert len(option.pr_plan) >= 1
            for pr in option.pr_plan:
                assert isinstance(pr, PRPlan)
                assert pr.order >= 1
                assert pr.title != ""
    
    @pytest.mark.asyncio  
    async def test_options_include_validation_steps(self, planner):
        """Test that options include validation steps."""
        affected_files = [
            AffectedFile(file_path="auth/login.py", change_type=ChangeType.MODIFY),
        ]
        
        options = await planner.generate_options(
            request="Add rate limiting to login endpoint",
            affected_files=affected_files,
            context=[],
            dependents=[],
            dependencies=[],
            repo_id="test-repo"
        )
        
        repo_metadata = {
            "primary_language": "python",
            "has_tests": True,
            "test_command": "pytest"
        }
        
        for option in options:
            option.validation_steps = planner.generate_validation_steps(
                option, repo_metadata
            )
            
            assert len(option.validation_steps) >= 1
            for step in option.validation_steps:
                assert isinstance(step, ValidationStep)
                assert step.description != ""
    
    @pytest.mark.asyncio
    async def test_options_include_assumptions_and_unknowns(self, planner):
        """Test that options explicitly list assumptions and unknowns."""
        affected_files = [
            AffectedFile(file_path="db/models.py", change_type=ChangeType.MODIFY),
            AffectedFile(file_path="db/migrations.py", change_type=ChangeType.CREATE),
        ]
        
        options = await planner.generate_options(
            request="Migrate from SQL to NoSQL database",
            affected_files=affected_files,
            context=[],
            dependents=["api/routes.py", "services/user.py"],
            dependencies=["config/db.py"],
            repo_id="test-repo"
        )
        
        # At least some options should have assumptions or unknowns
        has_assumptions = any(len(opt.assumptions) > 0 for opt in options)
        has_unknowns = any(len(opt.unknowns) > 0 for opt in options)
        
        # LLM should identify at least one assumption or unknown for a major refactor
        assert has_assumptions or has_unknowns


class TestRiskCalculatorIntegration:
    """Integration tests for risk calculator with real scenarios."""
    
    @pytest.fixture
    def calc(self):
        return RiskCalculator()
    
    def test_realistic_small_refactor(self, calc):
        """Test risk calculation for a small, safe refactor."""
        files = [
            AffectedFile(
                file_path="utils/format.py",
                change_type=ChangeType.MODIFY,
                lines_affected=20
            )
        ]
        
        result = calc.calculate(files, graph=None, repo_metadata={
            "has_tests": True,
            "test_files": ["tests/test_format.py"]
        })
        
        assert result.overall <= 4  # Small refactor should be low risk
        assert result.blast_radius <= 3
    
    def test_realistic_medium_refactor(self, calc):
        """Test risk calculation for a medium refactor."""
        files = [
            AffectedFile(file_path="auth/login.py", change_type=ChangeType.MODIFY, lines_affected=50),
            AffectedFile(file_path="auth/token.py", change_type=ChangeType.MODIFY, lines_affected=30),
            AffectedFile(file_path="auth/session.py", change_type=ChangeType.CREATE, lines_affected=100),
            AffectedFile(file_path="api/routes.py", change_type=ChangeType.MODIFY, lines_affected=20),
        ]
        
        result = calc.calculate(files, graph=None, repo_metadata={
            "has_tests": True,
            "test_files": ["tests/test_auth.py"]
        })
        
        # Medium refactor, touches auth = medium-high risk
        assert 4 <= result.overall <= 7
    
    def test_realistic_large_refactor(self, calc):
        """Test risk calculation for a large, risky refactor."""
        files = [
            AffectedFile(file_path="main.py", change_type=ChangeType.MODIFY, lines_affected=100),
            AffectedFile(file_path="config/settings.py", change_type=ChangeType.MODIFY, lines_affected=50),
            AffectedFile(file_path="auth/security.py", change_type=ChangeType.DELETE, lines_affected=200),
            AffectedFile(file_path="db/models.py", change_type=ChangeType.MOVE, lines_affected=300),
        ] + [
            AffectedFile(file_path=f"module{i}.py", change_type=ChangeType.MODIFY, lines_affected=50)
            for i in range(15)
        ]
        
        result = calc.calculate(files, graph=None, repo_metadata={
            "has_tests": False
        })
        
        # Large refactor with no tests = high risk
        assert result.overall >= 7
        assert result.test_coverage >= 7  # No tests = high coverage risk


class TestFullPipeline:
    """End-to-end integration tests for the complete refactoring pipeline."""
    
    @pytest.fixture
    def planner(self):
        return RefactorPlanner()
    
    @pytest.fixture
    def calc(self):
        return RiskCalculator()
    
    @pytest.mark.asyncio
    async def test_full_refactor_request_to_plan(self, planner, calc):
        """Test the full pipeline from request to scored plan."""
        # This simulates what would happen with a real repository
        
        # 1. User makes a request
        request = "Extract the database connection logic into a separate connection pool module"
        
        # 2. Analyze the request
        analysis = await planner.analyze_request(request, "test-repo")
        
        assert analysis.refactor_type in ["extract", "general"]
        
        # 3. Identify affected files (simulated)
        affected_files = [
            AffectedFile(file_path="db/connection.py", change_type=ChangeType.MODIFY, lines_affected=80),
            AffectedFile(file_path="db/pool.py", change_type=ChangeType.CREATE, lines_affected=120),
            AffectedFile(file_path="db/__init__.py", change_type=ChangeType.MODIFY, lines_affected=10),
        ]
        
        # 4. Generate options
        options = await planner.generate_options(
            request=request,
            affected_files=affected_files,
            context=[],
            dependents=["api/routes.py", "services/user.py"],
            dependencies=["config/database.py"],
            repo_id="test-repo"
        )
        
        assert len(options) >= 1
        
        # 5. Calculate risk for each option
        repo_metadata = {
            "has_tests": True,
            "test_files": ["tests/test_db.py"],
            "primary_language": "python",
            "test_command": "pytest",
            "lint_command": "flake8"
        }
        
        for option in options:
            option.risk_score = calc.calculate(
                affected_files=option.affected_files or affected_files,
                graph=None,
                repo_metadata=repo_metadata
            )
            option.pr_plan = planner.generate_pr_plan(option)
            option.validation_steps = planner.generate_validation_steps(option, repo_metadata)
        
        # 6. Create the final plan
        plan = RefactorPlan(
            repo_id="test-repo",
            request=request,
            options=options
        )
        
        # Verify the plan is complete
        assert plan.id != ""
        assert plan.repo_id == "test-repo"
        assert plan.request == request
        assert len(plan.options) >= 1
        
        # Each option should be complete
        for option in plan.options:
            assert option.title != ""
            assert option.risk_score is not None
            assert len(option.pr_plan) >= 1
            assert len(option.validation_steps) >= 1
        
        # Helper methods should work
        safest = plan.get_safest_option()
        assert safest is not None
        
        most_confident = plan.get_most_confident_option()
        assert most_confident is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
