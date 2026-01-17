"""
Refactor Routes
===============

API endpoints for generating refactor plans.

This module provides the REST API for the refactoring functionality:
- Generate risk-scored refactor plans
- List refactor plans for a repository
- Retrieve specific refactor plans

The refactor system uses graph analysis and LLM reasoning to:
1. Analyze the refactor request
2. Identify affected files via dependency graph
3. Calculate risk scores
4. Generate multiple options with PR breakdowns

ENDPOINTS:
    POST /repos/{id}/refactor       - Generate refactor plan
    GET  /repos/{id}/refactor       - List refactor plans
    GET  /repos/{id}/refactor/{pid} - Get specific plan

Authors: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from api.security import limiter, InputSanitizer

# FIXED: Don't use path params in router prefix
router = APIRouter(tags=["refactor"])


# =============================================================================
# Request/Response Models
# =============================================================================

class RefactorRequest(BaseModel):
    """Request to generate a refactor plan."""
    request: str = Field(
        ..., 
        description="Description of the refactoring to perform",
        min_length=10
    )


class RiskScoreResponse(BaseModel):
    """Risk score breakdown."""
    overall: int
    blast_radius: int
    complexity: int
    test_coverage: int


class AffectedFileResponse(BaseModel):
    """File affected by refactor."""
    file_path: str
    change_type: str
    change_description: str
    risk_level: str
    lines_affected: int


class PRPlanResponse(BaseModel):
    """PR in the refactor plan."""
    order: int
    title: str
    description: str
    type: str
    files: list[str]
    estimated_loc: int


class ValidationStepResponse(BaseModel):
    """Validation step."""
    order: int
    type: str
    description: str
    command: Optional[str] = None


class RefactorOptionResponse(BaseModel):
    """A refactor option with risk assessment."""
    id: str
    title: str
    description: str
    risk_score: RiskScoreResponse
    confidence: float
    affected_files: list[AffectedFileResponse]
    pr_plan: list[PRPlanResponse]
    validation_steps: list[ValidationStepResponse]
    assumptions: list[str]
    unknowns: list[str]


class RefactorPlanResponse(BaseModel):
    """Complete refactor plan."""
    id: str
    repo_id: str
    request: str
    options: list[RefactorOptionResponse]
    created_at: str
    selected_option_id: Optional[str] = None


class RefactorPlanListResponse(BaseModel):
    """List of refactor plans."""
    plans: list[RefactorPlanResponse]
    total: int


# =============================================================================
# In-memory storage for plans (TODO: Move to database)
# =============================================================================

_refactor_plans: dict[str, dict] = {}


# =============================================================================
# Endpoints
# =============================================================================

@router.post("/repos/{repo_id}/refactor")
@limiter.limit("10/minute")
async def generate_refactor_plan(
    request: Request,
    repo_id: str,
    refactor_request: RefactorRequest
) -> RefactorPlanResponse:
    """
    Generate a refactor plan with risk assessment.
    
    The system will:
    1. Analyze the refactor request
    2. Query the dependency graph for affected files
    3. Calculate risk scores based on blast radius, complexity, etc.
    4. Generate multiple options with different tradeoffs
    5. Create PR breakdown for each option
    
    Example requests:
    - "Extract authentication logic into a separate module"
    - "Split the UserService class into smaller services"
    - "Move database queries to a dedicated repository layer"
    """
    from core.orchestrator import orchestrator
    
    # Sanitize input
    refactor_request.request = InputSanitizer.sanitize_question(refactor_request.request)
    
    try:
        plan = await orchestrator.generate_refactor_plan(repo_id, refactor_request.request)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        import traceback
        print(f"REFACTOR ERROR: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error generating refactor plan: {e}")
    
    # Convert to response format
    options = []
    for opt in plan.options:
        options.append(RefactorOptionResponse(
            id=opt.id,
            title=opt.title,
            description=opt.description,
            risk_score=RiskScoreResponse(
                overall=opt.risk_score.overall,
                blast_radius=opt.risk_score.blast_radius,
                complexity=opt.risk_score.complexity,
                test_coverage=opt.risk_score.test_coverage
            ),
            confidence=opt.confidence,
            affected_files=[
                AffectedFileResponse(
                    file_path=f.file_path,
                    change_type=f.change_type.value if hasattr(f.change_type, 'value') else f.change_type,
                    change_description=f.change_description,
                    risk_level=f.risk_level.value if hasattr(f.risk_level, 'value') else f.risk_level,
                    lines_affected=f.lines_affected
                )
                for f in opt.affected_files
            ],
            pr_plan=[
                PRPlanResponse(
                    order=pr.order,
                    title=pr.title,
                    description=pr.description,
                    type=pr.type.value if hasattr(pr.type, 'value') else pr.type,
                    files=pr.files,
                    estimated_loc=pr.estimated_loc
                )
                for pr in opt.pr_plan
            ],
            validation_steps=[
                ValidationStepResponse(
                    order=vs.order,
                    type=vs.type.value if hasattr(vs.type, 'value') else vs.type,
                    description=vs.description,
                    command=vs.command
                )
                for vs in opt.validation_steps
            ],
            assumptions=opt.assumptions,
            unknowns=opt.unknowns
        ))
    
    response = RefactorPlanResponse(
        id=plan.id,
        repo_id=plan.repo_id,
        request=plan.request,
        options=options,
        created_at=plan.created_at.isoformat(),
        selected_option_id=plan.selected_option_id
    )
    
    # Store for later retrieval
    _refactor_plans[plan.id] = {
        "plan": plan,
        "response": response
    }
    
    return response


@router.get("/repos/{repo_id}/refactor")
async def list_refactor_plans(
    repo_id: str
) -> RefactorPlanListResponse:
    """List all refactor plans for a repository."""
    from core.orchestrator import orchestrator
    
    # Verify repo exists
    repo = await orchestrator.get_repository(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    # Filter plans for this repository
    plans = [
        data["response"]
        for data in _refactor_plans.values()
        if data["plan"].repo_id == repo_id
    ]
    
    return RefactorPlanListResponse(
        plans=plans,
        total=len(plans)
    )


@router.get("/repos/{repo_id}/refactor/{plan_id}")
async def get_refactor_plan(
    repo_id: str,
    plan_id: str
) -> RefactorPlanResponse:
    """Get a specific refactor plan."""
    from core.orchestrator import orchestrator
    
    # Verify repo exists
    repo = await orchestrator.get_repository(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    
    if plan_id not in _refactor_plans:
        raise HTTPException(status_code=404, detail="Refactor plan not found")
    
    data = _refactor_plans[plan_id]
    if data["plan"].repo_id != repo_id:
        raise HTTPException(status_code=404, detail="Refactor plan not found for this repository")
    
    return data["response"]