"""
Refactor Models
===============

Data models for refactor planning and risk assessment.

This module provides data structures for:
- Refactor plans with multiple options
- Risk scoring and assessment
- PR-based execution plans
- Validation steps

These models are used by the refactor planner to generate
actionable, risk-aware refactoring suggestions.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import uuid


# =============================================================================
# ENUMS
# =============================================================================

class ChangeType(str, Enum):
    """Types of changes that can be made to files."""
    MODIFY = "modify"
    CREATE = "create"
    DELETE = "delete"
    RENAME = "rename"
    MOVE = "move"


class RiskLevel(str, Enum):
    """Risk levels for individual changes."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class PRType(str, Enum):
    """Types of pull requests in a refactor plan."""
    PREP = "prep"          # Preparatory work (add tests, interfaces)
    REFACTOR = "refactor"  # Main refactoring work
    CLEANUP = "cleanup"    # Post-refactor cleanup
    TEST = "test"          # Test additions/modifications


class ValidationType(str, Enum):
    """Types of validation steps."""
    TEST = "test"
    TYPECHECK = "typecheck"
    LINT = "lint"
    BUILD = "build"
    MANUAL = "manual"


# =============================================================================
# RISK ASSESSMENT MODELS
# =============================================================================

class RiskFactor(BaseModel):
    """
    A single factor contributing to overall risk.
    
    Attributes:
        name: Name of the risk factor (e.g., "blast_radius")
        score: Risk score from 1-10
        weight: Weight of this factor in overall calculation (0-1)
        explanation: Human-readable explanation of the risk
    """
    name: str
    score: int = Field(ge=1, le=10)
    weight: float = Field(ge=0.0, le=1.0)
    explanation: str = ""


class RiskScore(BaseModel):
    """
    Complete risk assessment for a refactor option.
    
    Attributes:
        overall: Weighted overall risk score (1-10)
        blast_radius: How many files are affected (1-10)
        complexity: How complex the changes are (1-10)
        test_coverage: Risk from missing tests (1-10, higher = more risk)
        breakdown: Individual risk factors
    """
    overall: int = Field(ge=1, le=10, default=5)
    blast_radius: int = Field(ge=1, le=10, default=5)
    complexity: int = Field(ge=1, le=10, default=5)
    test_coverage: int = Field(ge=1, le=10, default=5)
    breakdown: list[RiskFactor] = Field(default_factory=list)
    
    def get_risk_label(self) -> str:
        """Returns human-readable risk label."""
        if self.overall <= 3:
            return "Low Risk"
        elif self.overall <= 6:
            return "Medium Risk"
        else:
            return "High Risk"
    
    def get_color(self) -> str:
        """Returns color code for UI display."""
        if self.overall <= 3:
            return "#22c55e"  # Green
        elif self.overall <= 6:
            return "#eab308"  # Yellow
        else:
            return "#ef4444"  # Red


# =============================================================================
# AFFECTED FILES
# =============================================================================

class AffectedFile(BaseModel):
    """
    A file affected by the refactor.
    
    Attributes:
        file_id: Unique identifier for the file
        file_path: Path to the file relative to repo root
        change_type: Type of change (modify, create, delete, etc.)
        change_description: Description of what changes
        risk_level: Risk level of this specific change
        lines_affected: Approximate number of lines affected
    """
    file_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_path: str
    change_type: ChangeType
    change_description: str = ""
    risk_level: RiskLevel = RiskLevel.LOW
    lines_affected: int = 0


# =============================================================================
# PR PLANNING
# =============================================================================

class PRPlan(BaseModel):
    """
    A single PR in the refactor plan.
    
    Attributes:
        order: Sequence number (1, 2, 3...)
        title: PR title
        description: Detailed description of the PR
        type: Type of PR (prep, refactor, cleanup, test)
        files: List of file paths affected
        dependencies: List of PR orders that must merge first
        estimated_loc: Estimated lines of code changed
    """
    order: int = Field(ge=1)
    title: str
    description: str = ""
    type: PRType = PRType.REFACTOR
    files: list[str] = Field(default_factory=list)
    dependencies: list[int] = Field(default_factory=list)
    estimated_loc: int = 0


# =============================================================================
# VALIDATION STEPS
# =============================================================================

class ValidationStep(BaseModel):
    """
    A step to validate the refactor worked correctly.
    
    Attributes:
        order: Sequence number for the validation steps
        type: Type of validation (test, typecheck, etc.)
        description: What this step validates
        command: Command to run (if applicable)
        expected_outcome: What success looks like
    """
    order: int = Field(ge=1)
    type: ValidationType
    description: str
    command: Optional[str] = None
    expected_outcome: str = ""


# =============================================================================
# REFACTOR OPTIONS AND PLANS
# =============================================================================

class RefactorOption(BaseModel):
    """
    A single refactor option/approach.
    
    Each refactor request may have multiple options with different
    risk/complexity tradeoffs.
    
    Attributes:
        id: Unique identifier for this option
        title: Short title for the approach
        description: Detailed description
        risk_score: Complete risk assessment
        confidence: How confident the system is in this option (0-1)
        affected_files: List of files that would be affected
        pr_plan: List of PRs to execute the refactor
        validation_steps: How to validate the refactor worked
        assumptions: Things assumed to be true
        unknowns: Things the system is uncertain about
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str = ""
    risk_score: RiskScore = Field(default_factory=RiskScore)
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    affected_files: list[AffectedFile] = Field(default_factory=list)
    pr_plan: list[PRPlan] = Field(default_factory=list)
    validation_steps: list[ValidationStep] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    
    def get_total_files_affected(self) -> int:
        """Returns total number of affected files."""
        return len(self.affected_files)
    
    def get_total_prs(self) -> int:
        """Returns total number of PRs in the plan."""
        return len(self.pr_plan)
    
    def get_estimated_effort(self) -> str:
        """Returns human-readable effort estimate."""
        total_loc = sum(pr.estimated_loc for pr in self.pr_plan)
        if total_loc < 100:
            return "Small (< 100 LOC)"
        elif total_loc < 500:
            return "Medium (100-500 LOC)"
        elif total_loc < 1000:
            return "Large (500-1000 LOC)"
        else:
            return "X-Large (> 1000 LOC)"


class RefactorPlan(BaseModel):
    """
    Complete refactor plan with multiple options.
    
    Attributes:
        id: Unique identifier for the plan
        repo_id: Repository this plan is for
        request: The original refactor request
        options: List of refactor options to choose from
        created_at: When the plan was created
        selected_option_id: Which option was selected (if any)
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    repo_id: str
    request: str
    options: list[RefactorOption] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    selected_option_id: Optional[str] = None
    
    def get_selected_option(self) -> Optional[RefactorOption]:
        """Returns the selected option, if any."""
        if not self.selected_option_id:
            return None
        for opt in self.options:
            if opt.id == self.selected_option_id:
                return opt
        return None
    
    def get_safest_option(self) -> Optional[RefactorOption]:
        """Returns the option with lowest risk score."""
        if not self.options:
            return None
        return min(self.options, key=lambda o: o.risk_score.overall)
    
    def get_most_confident_option(self) -> Optional[RefactorOption]:
        """Returns the option with highest confidence."""
        if not self.options:
            return None
        return max(self.options, key=lambda o: o.confidence)


# =============================================================================
# REFACTOR ANALYSIS (INTERMEDIATE RESULT)
# =============================================================================

class RefactorAnalysis(BaseModel):
    """
    Analysis of a refactor request before generating options.
    
    This is an intermediate result used internally by the planner.
    
    Attributes:
        request: The original request text
        refactor_type: Classified type of refactor
        target_files: Files that appear to be the target
        scope: Estimated scope (file, module, repo)
        keywords: Key terms extracted from the request
    """
    request: str
    refactor_type: str = "general"
    target_files: list[str] = Field(default_factory=list)
    scope: str = "module"  # file, module, or repo
    keywords: list[str] = Field(default_factory=list)