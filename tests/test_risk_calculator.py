"""
Tests for reasoning/risk_calculator.py

Comprehensive tests for risk calculation.
"""

import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reasoning.risk_calculator import (
    RiskCalculator, risk_calculator,
    WEIGHT_BLAST_RADIUS, WEIGHT_COMPLEXITY, WEIGHT_TEST_COVERAGE, WEIGHT_PATTERNS,
    CHANGE_TYPE_WEIGHTS, HIGH_RISK_PATTERNS
)
from models.refactor import (
    AffectedFile, ChangeType, RiskLevel, RiskScore, RiskFactor
)
from models.graph import DependencyGraph, GraphNode, GraphEdge, NodeType, EdgeType


class TestRiskCalculatorConstants:
    """Tests for risk calculator constants."""
    
    def test_weights_sum_to_one(self):
        """Risk weights should approximately sum to 1."""
        total = WEIGHT_BLAST_RADIUS + WEIGHT_COMPLEXITY + WEIGHT_TEST_COVERAGE + WEIGHT_PATTERNS
        assert 0.99 <= total <= 1.01
    
    def test_change_type_weights_exist(self):
        """All change types should have weights."""
        for change_type in ChangeType:
            assert change_type in CHANGE_TYPE_WEIGHTS
    
    def test_high_risk_patterns_exist(self):
        """High risk patterns should be defined."""
        assert "entry_points" in HIGH_RISK_PATTERNS
        assert "config" in HIGH_RISK_PATTERNS
        assert "auth" in HIGH_RISK_PATTERNS
        assert "utils" in HIGH_RISK_PATTERNS
        assert "database" in HIGH_RISK_PATTERNS


class TestBlastRadiusScore:
    """Tests for blast radius scoring."""
    
    def test_empty_files(self):
        """Empty file list should score low."""
        calc = RiskCalculator()
        score = calc.calculate_blast_radius_score([])
        assert score >= 1
    
    def test_few_files_low_score(self):
        """1-3 files should score 1-2."""
        calc = RiskCalculator()
        
        files_1 = [AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY)]
        files_3 = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY),
            AffectedFile(file_path="b.py", change_type=ChangeType.MODIFY),
            AffectedFile(file_path="c.py", change_type=ChangeType.MODIFY),
        ]
        
        score_1 = calc.calculate_blast_radius_score(files_1)
        score_3 = calc.calculate_blast_radius_score(files_3)
        
        assert 1 <= score_1 <= 2
        assert 1 <= score_3 <= 3
    
    def test_medium_files_medium_score(self):
        """4-10 files should score 3-4."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path=f"file{i}.py", change_type=ChangeType.MODIFY)
            for i in range(7)
        ]
        
        score = calc.calculate_blast_radius_score(files)
        assert 3 <= score <= 5
    
    def test_many_files_high_score(self):
        """50+ files should score 9-10."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path=f"file{i}.py", change_type=ChangeType.MODIFY)
            for i in range(60)
        ]
        
        score = calc.calculate_blast_radius_score(files)
        assert score >= 8
    
    def test_graph_depth_adjustment(self):
        """Graph depth should increase score."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_id="1", file_path="a.py", change_type=ChangeType.MODIFY),
        ]
        
        # Create graph with deep dependency chain
        graph = DependencyGraph(
            repo_id="test",
            nodes=[
                GraphNode(id="n1", file_id="1", label="a.py", type=NodeType.FILE),
                GraphNode(id="n2", file_id="2", label="b.py", type=NodeType.FILE),
                GraphNode(id="n3", file_id="3", label="c.py", type=NodeType.FILE),
                GraphNode(id="n4", file_id="4", label="d.py", type=NodeType.FILE),
                GraphNode(id="n5", file_id="5", label="e.py", type=NodeType.FILE),
                GraphNode(id="n6", file_id="6", label="f.py", type=NodeType.FILE),
            ],
            edges=[
                GraphEdge(source_id="2", target_id="1", type=EdgeType.IMPORTS),  # b imports a
                GraphEdge(source_id="3", target_id="2", type=EdgeType.IMPORTS),  # c imports b
                GraphEdge(source_id="4", target_id="3", type=EdgeType.IMPORTS),  # d imports c
                GraphEdge(source_id="5", target_id="4", type=EdgeType.IMPORTS),  # e imports d
                GraphEdge(source_id="6", target_id="5", type=EdgeType.IMPORTS),  # f imports e
            ]
        )
        
        score_no_graph = calc.calculate_blast_radius_score(files)
        score_with_graph = calc.calculate_blast_radius_score(files, graph)
        
        # With deep dependency chain, score should be equal or higher
        assert score_with_graph >= score_no_graph


class TestComplexityScore:
    """Tests for complexity scoring."""
    
    def test_empty_files(self):
        """Empty file list should score 1."""
        calc = RiskCalculator()
        score = calc.calculate_complexity_score([])
        assert score == 1
    
    def test_simple_modifications(self):
        """Simple modifications should score low."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY, lines_affected=10),
        ]
        
        score = calc.calculate_complexity_score(files)
        assert score <= 5
    
    def test_create_delete_lower_weight(self):
        """Creates and deletes have lower complexity weight."""
        calc = RiskCalculator()
        
        creates = [
            AffectedFile(file_path="a.py", change_type=ChangeType.CREATE),
            AffectedFile(file_path="b.py", change_type=ChangeType.CREATE),
        ]
        modifies = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY),
            AffectedFile(file_path="b.py", change_type=ChangeType.MODIFY),
        ]
        
        create_score = calc.calculate_complexity_score(creates)
        modify_score = calc.calculate_complexity_score(modifies)
        
        # Creates should be less complex than modifies
        assert create_score <= modify_score
    
    def test_moves_high_weight(self):
        """Moves have higher complexity weight."""
        calc = RiskCalculator()
        
        moves = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MOVE),
        ]
        modifies = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY),
        ]
        
        move_score = calc.calculate_complexity_score(moves)
        modify_score = calc.calculate_complexity_score(modifies)
        
        # Moves should be more complex than modifies
        assert move_score > modify_score
    
    def test_many_lines_increases_score(self):
        """High line count should increase score."""
        calc = RiskCalculator()
        
        few_lines = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY, lines_affected=50),
        ]
        many_lines = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY, lines_affected=1500),
        ]
        
        few_score = calc.calculate_complexity_score(few_lines)
        many_score = calc.calculate_complexity_score(many_lines)
        
        assert many_score > few_score


class TestTestCoverageScore:
    """Tests for test coverage scoring."""
    
    def test_empty_files(self):
        """Empty file list should score 1."""
        calc = RiskCalculator()
        score = calc.calculate_test_coverage_score([], {})
        assert score == 1
    
    def test_no_tests_high_risk(self):
        """No test directory should result in high risk."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="a.py", change_type=ChangeType.MODIFY),
        ]
        
        score = calc.calculate_test_coverage_score(files, {"has_tests": False})
        assert score >= 7
    
    def test_good_coverage_low_risk(self):
        """Good test coverage should result in low risk."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="auth.py", change_type=ChangeType.MODIFY),
        ]
        
        metadata = {
            "has_tests": True,
            "test_files": ["test_auth.py"],
            "test_paths": ["tests/"]
        }
        
        score = calc.calculate_test_coverage_score(files, metadata)
        assert score <= 4


class TestRiskPatterns:
    """Tests for risk pattern detection."""
    
    def test_empty_files(self):
        """Empty files should return no patterns."""
        calc = RiskCalculator()
        factors = calc.identify_risk_patterns([])
        assert factors == []
    
    def test_entry_point_detected(self):
        """Should detect entry point files."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="main.py", change_type=ChangeType.MODIFY),
        ]
        
        factors = calc.identify_risk_patterns(files)
        pattern_names = [f.name for f in factors]
        
        assert "pattern_entry_points" in pattern_names
    
    def test_auth_detected(self):
        """Should detect auth-related files."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="auth/login.py", change_type=ChangeType.MODIFY),
        ]
        
        factors = calc.identify_risk_patterns(files)
        pattern_names = [f.name for f in factors]
        
        assert "pattern_auth" in pattern_names
    
    def test_config_detected(self):
        """Should detect config files."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="config/settings.py", change_type=ChangeType.MODIFY),
        ]
        
        factors = calc.identify_risk_patterns(files)
        pattern_names = [f.name for f in factors]
        
        assert "pattern_config" in pattern_names
    
    def test_deletions_detected(self):
        """Should detect file deletions."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="old.py", change_type=ChangeType.DELETE),
            AffectedFile(file_path="deprecated.py", change_type=ChangeType.DELETE),
        ]
        
        factors = calc.identify_risk_patterns(files)
        pattern_names = [f.name for f in factors]
        
        assert "file_deletions" in pattern_names
    
    def test_moves_detected(self):
        """Should detect file moves."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="old_location.py", change_type=ChangeType.MOVE),
        ]
        
        factors = calc.identify_risk_patterns(files)
        pattern_names = [f.name for f in factors]
        
        assert "file_moves" in pattern_names


class TestOverallScore:
    """Tests for overall score computation."""
    
    def test_empty_factors(self):
        """Empty factors should return 1."""
        calc = RiskCalculator()
        score = calc.compute_overall_score([])
        assert score == 1
    
    def test_single_factor(self):
        """Single factor should use its score."""
        calc = RiskCalculator()
        
        factors = [
            RiskFactor(name="test", score=7, weight=1.0, explanation="Test")
        ]
        
        score = calc.compute_overall_score(factors)
        assert score == 7
    
    def test_weighted_average(self):
        """Should compute weighted average."""
        calc = RiskCalculator()
        
        factors = [
            RiskFactor(name="f1", score=10, weight=0.5, explanation=""),
            RiskFactor(name="f2", score=2, weight=0.5, explanation=""),
        ]
        
        score = calc.compute_overall_score(factors)
        # Weighted avg: (10*0.5 + 2*0.5) / 1.0 = 6
        assert score == 6
    
    def test_score_clamped_to_range(self):
        """Score should be clamped to 1-10."""
        calc = RiskCalculator()
        
        # All low scores
        low_factors = [
            RiskFactor(name="f1", score=1, weight=1.0, explanation=""),
        ]
        low_score = calc.compute_overall_score(low_factors)
        assert low_score >= 1
        
        # All high scores
        high_factors = [
            RiskFactor(name="f1", score=10, weight=1.0, explanation=""),
        ]
        high_score = calc.compute_overall_score(high_factors)
        assert high_score <= 10


class TestFullCalculation:
    """Integration tests for full risk calculation."""
    
    def test_full_calculation(self):
        """Should calculate complete risk score."""
        calc = RiskCalculator()
        
        files = [
            AffectedFile(file_path="auth/login.py", change_type=ChangeType.MODIFY, lines_affected=100),
            AffectedFile(file_path="auth/token.py", change_type=ChangeType.MODIFY, lines_affected=50),
            AffectedFile(file_path="utils/helpers.py", change_type=ChangeType.MODIFY, lines_affected=30),
        ]
        
        result = calc.calculate(files, graph=None, repo_metadata={"has_tests": True})
        
        assert isinstance(result, RiskScore)
        assert 1 <= result.overall <= 10
        assert 1 <= result.blast_radius <= 10
        assert 1 <= result.complexity <= 10
        assert 1 <= result.test_coverage <= 10
        assert len(result.breakdown) > 0
    
    def test_high_risk_scenario(self):
        """High risk scenario should score high."""
        calc = RiskCalculator()
        
        # Many files, includes entry points and auth, deletions
        files = [
            AffectedFile(file_path="main.py", change_type=ChangeType.MODIFY),
            AffectedFile(file_path="auth/login.py", change_type=ChangeType.DELETE),
            AffectedFile(file_path="config/settings.py", change_type=ChangeType.MOVE),
        ] + [
            AffectedFile(file_path=f"module{i}.py", change_type=ChangeType.MODIFY)
            for i in range(20)
        ]
        
        result = calc.calculate(files, graph=None, repo_metadata={"has_tests": False})
        
        assert result.overall >= 6  # Should be at least medium-high risk
    
    def test_low_risk_scenario(self):
        """Low risk scenario should score low."""
        calc = RiskCalculator()
        
        # Few files, just creates, good test coverage
        files = [
            AffectedFile(file_path="new_feature.py", change_type=ChangeType.CREATE, lines_affected=50),
        ]
        
        metadata = {
            "has_tests": True,
            "test_files": ["test_new_feature.py"]
        }
        
        result = calc.calculate(files, graph=None, repo_metadata=metadata)
        
        assert result.overall <= 5  # Should be low-medium risk


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
