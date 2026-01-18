"""
Tests for models/refactor.py

Comprehensive tests for refactor data models.
"""

import pytest
import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.refactor import (
    ChangeType, RiskLevel, PRType, ValidationType,
    RiskFactor, RiskScore, AffectedFile, PRPlan,
    ValidationStep, RefactorOption, RefactorPlan, RefactorAnalysis
)


class TestEnums:
    """Tests for enum values."""
    
    def test_change_type_values(self):
        """ChangeType enum should have expected values."""
        assert ChangeType.MODIFY.value == "modify"
        assert ChangeType.CREATE.value == "create"
        assert ChangeType.DELETE.value == "delete"
        assert ChangeType.RENAME.value == "rename"
        assert ChangeType.MOVE.value == "move"
    
    def test_risk_level_values(self):
        """RiskLevel enum should have expected values."""
        assert RiskLevel.LOW.value == "low"
        assert RiskLevel.MEDIUM.value == "medium"
        assert RiskLevel.HIGH.value == "high"
    
    def test_pr_type_values(self):
        """PRType enum should have expected values."""
        assert PRType.PREP.value == "prep"
        assert PRType.REFACTOR.value == "refactor"
        assert PRType.CLEANUP.value == "cleanup"
        assert PRType.TEST.value == "test"
    
    def test_validation_type_values(self):
        """ValidationType enum should have expected values."""
        assert ValidationType.TEST.value == "test"
        assert ValidationType.TYPECHECK.value == "typecheck"
        assert ValidationType.LINT.value == "lint"
        assert ValidationType.BUILD.value == "build"
        assert ValidationType.MANUAL.value == "manual"


class TestRiskFactor:
    """Tests for RiskFactor model."""
    
    def test_creation(self):
        """Should create RiskFactor with valid data."""
        factor = RiskFactor(
            name="blast_radius",
            score=5,
            weight=0.35,
            explanation="Moderate impact"
        )
        assert factor.name == "blast_radius"
        assert factor.score == 5
        assert factor.weight == 0.35
    
    def test_score_bounds(self):
        """Score should be constrained to 1-10."""
        # Valid scores
        RiskFactor(name="test", score=1, weight=0.5)
        RiskFactor(name="test", score=10, weight=0.5)
        
        # Invalid scores should raise validation error
        with pytest.raises(Exception):
            RiskFactor(name="test", score=0, weight=0.5)
        with pytest.raises(Exception):
            RiskFactor(name="test", score=11, weight=0.5)
    
    def test_weight_bounds(self):
        """Weight should be constrained to 0-1."""
        # Valid weights
        RiskFactor(name="test", score=5, weight=0.0)
        RiskFactor(name="test", score=5, weight=1.0)
        
        # Invalid weights should raise validation error
        with pytest.raises(Exception):
            RiskFactor(name="test", score=5, weight=-0.1)
        with pytest.raises(Exception):
            RiskFactor(name="test", score=5, weight=1.1)


class TestRiskScore:
    """Tests for RiskScore model."""
    
    def test_creation_with_defaults(self):
        """Should create RiskScore with default values."""
        score = RiskScore()
        assert score.overall == 5
        assert score.blast_radius == 5
        assert score.complexity == 5
        assert score.test_coverage == 5
        assert score.breakdown == []
    
    def test_get_risk_label(self):
        """Should return correct risk label."""
        low = RiskScore(overall=2)
        medium = RiskScore(overall=5)
        high = RiskScore(overall=8)
        
        assert low.get_risk_label() == "Low Risk"
        assert medium.get_risk_label() == "Medium Risk"
        assert high.get_risk_label() == "High Risk"
    
    def test_get_color(self):
        """Should return correct color code."""
        low = RiskScore(overall=2)
        medium = RiskScore(overall=5)
        high = RiskScore(overall=8)
        
        assert low.get_color() == "#22c55e"  # Green
        assert medium.get_color() == "#eab308"  # Yellow
        assert high.get_color() == "#ef4444"  # Red
    
    def test_edge_case_scores(self):
        """Should handle edge case scores correctly."""
        # Score of 3 is boundary of low
        assert RiskScore(overall=3).get_risk_label() == "Low Risk"
        # Score of 6 is boundary of medium
        assert RiskScore(overall=6).get_risk_label() == "Medium Risk"
        # Score of 7 should be high
        assert RiskScore(overall=7).get_risk_label() == "High Risk"


class TestAffectedFile:
    """Tests for AffectedFile model."""
    
    def test_creation(self):
        """Should create AffectedFile with required fields."""
        file = AffectedFile(
            file_path="src/auth.py",
            change_type=ChangeType.MODIFY
        )
        assert file.file_path == "src/auth.py"
        assert file.change_type == ChangeType.MODIFY
    
    def test_default_values(self):
        """Should have sensible defaults."""
        file = AffectedFile(
            file_path="test.py",
            change_type=ChangeType.CREATE
        )
        assert file.change_description == ""
        assert file.risk_level == RiskLevel.LOW
        assert file.lines_affected == 0
    
    def test_auto_generated_id(self):
        """Should auto-generate file_id."""
        file = AffectedFile(
            file_path="test.py",
            change_type=ChangeType.MODIFY
        )
        assert file.file_id is not None
        assert len(file.file_id) > 0


class TestPRPlan:
    """Tests for PRPlan model."""
    
    def test_creation(self):
        """Should create PRPlan with required fields."""
        pr = PRPlan(
            order=1,
            title="Add tests"
        )
        assert pr.order == 1
        assert pr.title == "Add tests"
    
    def test_default_values(self):
        """Should have sensible defaults."""
        pr = PRPlan(order=1, title="Test")
        assert pr.description == ""
        assert pr.type == PRType.REFACTOR
        assert pr.files == []
        assert pr.dependencies == []
        assert pr.estimated_loc == 0
    
    def test_order_validation(self):
        """Order should be >= 1."""
        PRPlan(order=1, title="Test")  # Valid
        
        with pytest.raises(Exception):
            PRPlan(order=0, title="Test")


class TestValidationStep:
    """Tests for ValidationStep model."""
    
    def test_creation(self):
        """Should create ValidationStep correctly."""
        step = ValidationStep(
            order=1,
            type=ValidationType.TEST,
            description="Run unit tests"
        )
        assert step.order == 1
        assert step.type == ValidationType.TEST
    
    def test_command_optional(self):
        """Command should be optional."""
        step = ValidationStep(
            order=1,
            type=ValidationType.MANUAL,
            description="Review code changes"
        )
        assert step.command is None


class TestRefactorOption:
    """Tests for RefactorOption model."""
    
    def test_creation(self):
        """Should create RefactorOption correctly."""
        option = RefactorOption(
            title="Extract Service",
            description="Extract into separate service"
        )
        assert option.title == "Extract Service"
    
    def test_auto_generated_id(self):
        """Should auto-generate id."""
        option = RefactorOption(title="Test")
        assert option.id is not None
    
    def test_get_total_files_affected(self):
        """Should count affected files."""
        option = RefactorOption(
            title="Test",
            affected_files=[
                AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY),
                AffectedFile(file_path="b.py", change_type=ChangeType.CREATE),
                AffectedFile(file_path="c.py", change_type=ChangeType.DELETE),
            ]
        )
        assert option.get_total_files_affected() == 3
    
    def test_get_total_prs(self):
        """Should count PRs in plan."""
        option = RefactorOption(
            title="Test",
            pr_plan=[
                PRPlan(order=1, title="PR1"),
                PRPlan(order=2, title="PR2"),
            ]
        )
        assert option.get_total_prs() == 2
    
    def test_get_estimated_effort(self):
        """Should estimate effort based on LOC."""
        small = RefactorOption(
            title="Small",
            pr_plan=[PRPlan(order=1, title="P", estimated_loc=50)]
        )
        medium = RefactorOption(
            title="Medium",
            pr_plan=[PRPlan(order=1, title="P", estimated_loc=300)]
        )
        large = RefactorOption(
            title="Large",
            pr_plan=[PRPlan(order=1, title="P", estimated_loc=800)]
        )
        xlarge = RefactorOption(
            title="XLarge",
            pr_plan=[PRPlan(order=1, title="P", estimated_loc=2000)]
        )
        
        assert "Small" in small.get_estimated_effort()
        assert "Medium" in medium.get_estimated_effort()
        assert "Large" in large.get_estimated_effort()
        assert "X-Large" in xlarge.get_estimated_effort()
    
    def test_confidence_bounds(self):
        """Confidence should be 0-1."""
        RefactorOption(title="Test", confidence=0.0)  # Valid
        RefactorOption(title="Test", confidence=1.0)  # Valid
        
        with pytest.raises(Exception):
            RefactorOption(title="Test", confidence=-0.1)
        with pytest.raises(Exception):
            RefactorOption(title="Test", confidence=1.1)


class TestRefactorPlan:
    """Tests for RefactorPlan model."""
    
    def test_creation(self):
        """Should create RefactorPlan correctly."""
        plan = RefactorPlan(
            repo_id="my-repo",
            request="Extract auth module"
        )
        assert plan.repo_id == "my-repo"
        assert plan.request == "Extract auth module"
    
    def test_auto_generated_id(self):
        """Should auto-generate id."""
        plan = RefactorPlan(repo_id="test", request="test")
        assert plan.id is not None
    
    def test_created_at_default(self):
        """Should set created_at to now."""
        plan = RefactorPlan(repo_id="test", request="test")
        assert plan.created_at is not None
        assert isinstance(plan.created_at, datetime)
    
    def test_get_selected_option(self):
        """Should return selected option when set."""
        opt1 = RefactorOption(title="Option 1")
        opt2 = RefactorOption(title="Option 2")
        
        plan = RefactorPlan(
            repo_id="test",
            request="test",
            options=[opt1, opt2],
            selected_option_id=opt2.id
        )
        
        selected = plan.get_selected_option()
        assert selected is not None
        assert selected.title == "Option 2"
    
    def test_get_selected_option_none(self):
        """Should return None when no option selected."""
        plan = RefactorPlan(repo_id="test", request="test")
        assert plan.get_selected_option() is None
    
    def test_get_safest_option(self):
        """Should return option with lowest risk."""
        opt1 = RefactorOption(title="Risky", risk_score=RiskScore(overall=8))
        opt2 = RefactorOption(title="Safe", risk_score=RiskScore(overall=2))
        opt3 = RefactorOption(title="Medium", risk_score=RiskScore(overall=5))
        
        plan = RefactorPlan(
            repo_id="test",
            request="test",
            options=[opt1, opt2, opt3]
        )
        
        safest = plan.get_safest_option()
        assert safest is not None
        assert safest.title == "Safe"
    
    def test_get_most_confident_option(self):
        """Should return option with highest confidence."""
        opt1 = RefactorOption(title="Unsure", confidence=0.5)
        opt2 = RefactorOption(title="Confident", confidence=0.9)
        opt3 = RefactorOption(title="Mid", confidence=0.7)
        
        plan = RefactorPlan(
            repo_id="test",
            request="test",
            options=[opt1, opt2, opt3]
        )
        
        most_confident = plan.get_most_confident_option()
        assert most_confident is not None
        assert most_confident.title == "Confident"
    
    def test_empty_options_handling(self):
        """Should handle empty options list."""
        plan = RefactorPlan(repo_id="test", request="test", options=[])
        assert plan.get_safest_option() is None
        assert plan.get_most_confident_option() is None


class TestRefactorAnalysis:
    """Tests for RefactorAnalysis model."""
    
    def test_creation(self):
        """Should create RefactorAnalysis correctly."""
        analysis = RefactorAnalysis(request="Extract auth module")
        assert analysis.request == "Extract auth module"
    
    def test_default_values(self):
        """Should have sensible defaults."""
        analysis = RefactorAnalysis(request="test")
        assert analysis.refactor_type == "general"
        assert analysis.target_files == []
        assert analysis.scope == "module"
        assert analysis.keywords == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
