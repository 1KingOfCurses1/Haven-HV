"""
Risk Calculator
===============

Calculates risk scores for refactor options.

FUNCTIONALITY:
- Calculate blast radius from graph
- Assess complexity of changes
- Check test coverage
- Identify high-risk patterns
- Generate overall risk score

RISK WEIGHTS:
- blast_radius: 0.35
- complexity: 0.25
- test_coverage: 0.25
- patterns: 0.15

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from typing import Optional

from models.refactor import (
    RiskScore, RiskFactor, AffectedFile, ChangeType, RiskLevel
)
from models.graph import DependencyGraph


# =============================================================================
# CONSTANTS
# =============================================================================

# Risk factor weights
WEIGHT_BLAST_RADIUS = 0.35
WEIGHT_COMPLEXITY = 0.25
WEIGHT_TEST_COVERAGE = 0.25
WEIGHT_PATTERNS = 0.15

# Change type complexity weights
CHANGE_TYPE_WEIGHTS = {
    ChangeType.MODIFY: 1.0,
    ChangeType.CREATE: 0.5,
    ChangeType.DELETE: 0.5,
    ChangeType.RENAME: 2.0,
    ChangeType.MOVE: 3.0,
}

# High-risk file patterns
HIGH_RISK_PATTERNS = {
    "entry_points": ["main.py", "index.ts", "index.js", "app.py", "server.py"],
    "config": ["config", "settings", ".env", "conf"],
    "auth": ["auth", "login", "password", "token", "jwt", "security"],
    "utils": ["utils", "helpers", "common", "shared", "lib"],
    "database": ["db", "database", "model", "schema", "migration"],
}


# =============================================================================
# RISK CALCULATOR CLASS
# =============================================================================

class RiskCalculator:
    """
    Calculates comprehensive risk scores for refactor operations.
    
    Uses graph analysis, change type assessment, and pattern detection
    to produce a weighted risk score.
    """
    
    def calculate(
        self,
        affected_files: list[AffectedFile],
        graph: Optional[DependencyGraph] = None,
        repo_metadata: Optional[dict] = None
    ) -> RiskScore:
        """
        Main entry point. Returns complete risk assessment.
        
        Args:
            affected_files: List of files affected by the refactor
            graph: Dependency graph for structural analysis
            repo_metadata: Additional repository info (test paths, etc.)
        
        Returns:
            Complete RiskScore with breakdown
        """
        repo_metadata = repo_metadata or {}
        
        # Calculate individual factor scores
        blast_radius_score = self.calculate_blast_radius_score(affected_files, graph)
        complexity_score = self.calculate_complexity_score(affected_files)
        test_coverage_score = self.calculate_test_coverage_score(
            affected_files, repo_metadata
        )
        pattern_factors = self.identify_risk_patterns(affected_files)
        
        # Create risk factors list
        factors = [
            RiskFactor(
                name="blast_radius",
                score=blast_radius_score,
                weight=WEIGHT_BLAST_RADIUS,
                explanation=self._blast_radius_explanation(len(affected_files))
            ),
            RiskFactor(
                name="complexity",
                score=complexity_score,
                weight=WEIGHT_COMPLEXITY,
                explanation=self._complexity_explanation(affected_files)
            ),
            RiskFactor(
                name="test_coverage",
                score=test_coverage_score,
                weight=WEIGHT_TEST_COVERAGE,
                explanation=self._test_coverage_explanation(test_coverage_score)
            ),
        ]
        
        # Add pattern-specific factors
        factors.extend(pattern_factors)
        
        # Compute overall score
        overall = self.compute_overall_score(factors)
        
        return RiskScore(
            overall=overall,
            blast_radius=blast_radius_score,
            complexity=complexity_score,
            test_coverage=test_coverage_score,
            breakdown=factors
        )
    
    def calculate_blast_radius_score(
        self,
        affected_files: list[AffectedFile],
        graph: Optional[DependencyGraph] = None
    ) -> int:
        """
        Scores blast radius from 1-10.
        Based on: number of affected files, depth of dependency chain.
        
        Scoring:
        - 1-3 files: 1-2
        - 4-10 files: 3-4
        - 11-25 files: 5-6
        - 26-50 files: 7-8
        - 50+ files: 9-10
        
        Args:
            affected_files: List of affected files
            graph: Dependency graph for depth analysis
        
        Returns:
            Score from 1-10
        """
        file_count = len(affected_files)
        
        # Base score from file count
        if file_count <= 3:
            base_score = 1 + (file_count - 1) * 0.5  # 1-2
        elif file_count <= 10:
            base_score = 3 + (file_count - 4) * 0.17  # 3-4
        elif file_count <= 25:
            base_score = 5 + (file_count - 11) * 0.07  # 5-6
        elif file_count <= 50:
            base_score = 7 + (file_count - 26) * 0.04  # 7-8
        else:
            base_score = 9 + min(1, (file_count - 50) * 0.01)  # 9-10
        
        # Adjust for dependency depth if graph available
        if graph:
            depth = self._calculate_dependency_depth(affected_files, graph)
            if depth > 5:
                base_score = min(10, base_score + 1)
            elif depth > 3:
                base_score = min(10, base_score + 0.5)
        
        return max(1, min(10, round(base_score)))
    
    def calculate_complexity_score(
        self,
        affected_files: list[AffectedFile]
    ) -> int:
        """
        Scores complexity from 1-10.
        Based on: types of changes, number of lines affected.
        
        Args:
            affected_files: List of affected files
        
        Returns:
            Score from 1-10
        """
        if not affected_files:
            return 1
        
        # Calculate weighted complexity from change types
        total_weight = 0
        total_lines = 0
        
        for file in affected_files:
            weight = CHANGE_TYPE_WEIGHTS.get(file.change_type, 1.0)
            total_weight += weight
            total_lines += file.lines_affected
        
        # Normalize weights
        avg_weight = total_weight / len(affected_files)
        
        # Score based on average complexity weight
        if avg_weight <= 0.5:
            base_score = 2
        elif avg_weight <= 1.0:
            base_score = 4
        elif avg_weight <= 1.5:
            base_score = 5
        elif avg_weight <= 2.0:
            base_score = 7
        else:
            base_score = 9
        
        # Adjust for total lines affected
        if total_lines > 1000:
            base_score = min(10, base_score + 2)
        elif total_lines > 500:
            base_score = min(10, base_score + 1)
        elif total_lines > 200:
            base_score = min(10, base_score + 0.5)
        
        return max(1, min(10, round(base_score)))
    
    def calculate_test_coverage_score(
        self,
        affected_files: list[AffectedFile],
        repo_metadata: dict
    ) -> int:
        """
        Scores test coverage risk from 1-10.
        Higher score = more risk due to missing tests.
        
        Checks:
        - Do affected files have corresponding test files?
        - Does repo have any test directory?
        - Are modified functions tested?
        
        Args:
            affected_files: List of affected files
            repo_metadata: Repo info including test paths
        
        Returns:
            Score from 1-10 (higher = more risk from missing tests)
        """
        if not affected_files:
            return 1
        
        # Check if repo has tests
        test_paths = repo_metadata.get("test_paths", [])
        has_tests = bool(test_paths) or repo_metadata.get("has_tests", False)
        
        if not has_tests:
            # No tests = high risk
            return 8
        
        # Count files with corresponding tests
        tested_count = 0
        for file in affected_files:
            if self._has_test_coverage(file.file_path, test_paths, repo_metadata):
                tested_count += 1
        
        # Calculate coverage percentage
        coverage = tested_count / len(affected_files) if affected_files else 0
        
        # Score inversely proportional to coverage
        if coverage >= 0.9:
            return 2  # 90%+ coverage = low risk
        elif coverage >= 0.7:
            return 3
        elif coverage >= 0.5:
            return 5
        elif coverage >= 0.3:
            return 7
        else:
            return 8  # Less than 30% coverage = high risk
    
    def identify_risk_patterns(
        self,
        affected_files: list[AffectedFile]
    ) -> list[RiskFactor]:
        """
        Identifies specific high-risk patterns.
        
        Patterns detected:
        - Modifying entry points (main.py, index.ts)
        - Changing config files
        - Touching auth/security code
        - Modifying shared utilities
        - Circular dependency involvement
        
        Args:
            affected_files: List of affected files
        
        Returns:
            List of RiskFactor objects for detected patterns
        """
        factors = []
        
        for pattern_name, patterns in HIGH_RISK_PATTERNS.items():
            matching_files = []
            for file in affected_files:
                file_path_lower = file.file_path.lower()
                if any(p in file_path_lower for p in patterns):
                    matching_files.append(file.file_path)
            
            if matching_files:
                severity = self._get_pattern_severity(pattern_name, len(matching_files))
                factors.append(RiskFactor(
                    name=f"pattern_{pattern_name}",
                    score=severity,
                    weight=WEIGHT_PATTERNS / len(HIGH_RISK_PATTERNS),
                    explanation=f"Changes {pattern_name} code: {', '.join(matching_files[:3])}"
                ))
        
        # Check for high-risk change types
        delete_count = sum(1 for f in affected_files if f.change_type == ChangeType.DELETE)
        if delete_count > 0:
            factors.append(RiskFactor(
                name="file_deletions",
                score=min(10, 5 + delete_count),
                weight=WEIGHT_PATTERNS / 5,
                explanation=f"Deleting {delete_count} file(s)"
            ))
        
        move_count = sum(1 for f in affected_files if f.change_type == ChangeType.MOVE)
        if move_count > 0:
            factors.append(RiskFactor(
                name="file_moves",
                score=min(10, 4 + move_count),
                weight=WEIGHT_PATTERNS / 5,
                explanation=f"Moving {move_count} file(s)"
            ))
        
        return factors
    
    def compute_overall_score(self, factors: list[RiskFactor]) -> int:
        """
        Computes weighted average of all risk factors.
        Rounds to nearest integer 1-10.
        
        Args:
            factors: List of RiskFactor objects
        
        Returns:
            Overall score from 1-10
        """
        if not factors:
            return 1
        
        total_weight = sum(f.weight for f in factors)
        if total_weight == 0:
            return 5  # Default middle score
        
        weighted_sum = sum(f.score * f.weight for f in factors)
        overall = weighted_sum / total_weight
        
        return max(1, min(10, round(overall)))
    
    def _calculate_dependency_depth(
        self,
        affected_files: list[AffectedFile],
        graph: DependencyGraph
    ) -> int:
        """Calculates maximum dependency chain depth."""
        if not graph or not affected_files:
            return 0
        
        affected_file_ids = {f.file_id for f in affected_files}
        
        # Build adjacency list
        dependents = {}
        for edge in graph.edges:
            if edge.target_id not in dependents:
                dependents[edge.target_id] = []
            dependents[edge.target_id].append(edge.source_id)
        
        # BFS to find max depth
        max_depth = 0
        for file_id in affected_file_ids:
            depth = self._bfs_depth(file_id, dependents)
            max_depth = max(max_depth, depth)
        
        return max_depth
    
    def _bfs_depth(self, start_id: str, adjacency: dict) -> int:
        """BFS to find dependency depth."""
        visited = set()
        queue = [(start_id, 0)]
        max_depth = 0
        
        while queue:
            node_id, depth = queue.pop(0)
            if node_id in visited:
                continue
            visited.add(node_id)
            max_depth = max(max_depth, depth)
            
            for neighbor in adjacency.get(node_id, []):
                if neighbor not in visited:
                    queue.append((neighbor, depth + 1))
        
        return max_depth
    
    def _has_test_coverage(
        self,
        file_path: str,
        test_paths: list,
        repo_metadata: dict
    ) -> bool:
        """Checks if a file has corresponding test coverage."""
        file_name = file_path.split('/')[-1].split('\\')[-1]
        base_name = file_name.rsplit('.', 1)[0]
        
        # Common test file naming patterns
        test_patterns = [
            f"test_{base_name}",
            f"{base_name}_test",
            f"{base_name}.test",
            f"test_{base_name.replace('_', '')}",
        ]
        
        test_files = repo_metadata.get("test_files", [])
        
        for test_file in test_files:
            test_base = test_file.split('/')[-1].split('\\')[-1].rsplit('.', 1)[0].lower()
            if any(pattern.lower() in test_base for pattern in test_patterns):
                return True
        
        return False
    
    def _get_pattern_severity(self, pattern_name: str, count: int) -> int:
        """Gets risk severity for a pattern based on category and count."""
        base_severity = {
            "entry_points": 7,
            "config": 6,
            "auth": 8,
            "utils": 5,
            "database": 7,
        }.get(pattern_name, 5)
        
        # Increase severity with more files
        if count > 3:
            base_severity = min(10, base_severity + 2)
        elif count > 1:
            base_severity = min(10, base_severity + 1)
        
        return base_severity
    
    def _blast_radius_explanation(self, file_count: int) -> str:
        """Generates explanation for blast radius score."""
        if file_count <= 3:
            return f"Low impact: only {file_count} files affected"
        elif file_count <= 10:
            return f"Moderate impact: {file_count} files affected"
        elif file_count <= 25:
            return f"Significant impact: {file_count} files affected"
        else:
            return f"High impact: {file_count} files affected"
    
    def _complexity_explanation(self, affected_files: list[AffectedFile]) -> str:
        """Generates explanation for complexity score."""
        change_types = {}
        for f in affected_files:
            ct = f.change_type.value
            change_types[ct] = change_types.get(ct, 0) + 1
        
        parts = [f"{v} {k}" for k, v in change_types.items()]
        return "Changes: " + ", ".join(parts)
    
    def _test_coverage_explanation(self, score: int) -> str:
        """Generates explanation for test coverage score."""
        if score <= 3:
            return "Good test coverage for affected code"
        elif score <= 5:
            return "Partial test coverage"
        elif score <= 7:
            return "Limited test coverage"
        else:
            return "Poor or no test coverage"


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

risk_calculator = RiskCalculator()


"""
OWNER: Shan Truong
"""