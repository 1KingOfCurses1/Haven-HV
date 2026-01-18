"""
Refactor Planner
================

Generates safe, incremental refactor plans with risk assessment.

FUNCTIONALITY:
- Analyze refactor request
- Identify affected files using graph
- Generate multiple refactor options
- Break down into PR-sized steps
- Calculate risk scores
- Generate validation steps

This is the core reasoning engine that takes natural language
refactor requests and produces actionable, risk-scored plans
broken into reviewable PRs.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import json
from typing import Optional
import uuid

from models.refactor import (
    RefactorPlan, RefactorOption, RefactorAnalysis,
    AffectedFile, PRPlan, ValidationStep, RiskScore,
    ChangeType, RiskLevel, PRType, ValidationType
)
from models.question import RetrievedChunk
from models.graph import DependencyGraph
from ai.llm_client import llm_client, LLMOptions
from ai.retrieval_service import retrieval_service, RetrievalOptions
from ai.prompts import (
    REFACTOR_SYSTEM_PROMPT, REFACTOR_PROMPT, REFACTOR_ANALYSIS_PROMPT,
    format_prompt, format_context, format_file_list
)
from reasoning.risk_calculator import risk_calculator
from storage.graph_store import get_graph
from storage.file_store import file_store
from core.config import config


# =============================================================================
# REFACTOR PLANNER
# =============================================================================

class RefactorPlanner:
    """
    Generates comprehensive refactor plans with multiple options.
    
    The planner:
    1. Analyzes what the request is asking for
    2. Finds relevant code and affected files
    3. Uses graph analysis to determine blast radius
    4. Generates multiple options via LLM
    5. Scores each option for risk
    6. Breaks options into PR-sized steps
    """
    
    def __init__(self):
        self._llm = llm_client
        self._retrieval = retrieval_service
        self._risk_calc = risk_calculator
    
    async def plan(
        self,
        repo_id: str,
        request: str
    ) -> RefactorPlan:
        """
        Main entry point. Returns complete refactor plan with options.
        
        Args:
            repo_id: Repository to refactor
            request: Natural language refactor request
        
        Returns:
            RefactorPlan with multiple options
        """
        # Step 1: Analyze the request
        analysis = await self.analyze_request(request, repo_id)
        
        # Step 2: Get dependency graph
        graph = await get_graph(repo_id)
        
        # Step 3: Retrieve relevant code context
        context_chunks = await self._retrieval.retrieve(
            repo_id=repo_id,
            query=request,
            options=RetrievalOptions(top_k=15, include_context=True)
        )
        
        # Step 4: Identify affected files using analysis and graph
        affected_files = await self.identify_affected_files(
            repo_id=repo_id,
            target_files=analysis.target_files,
            graph=graph
        )
        
        # Step 5: Get dependency information for context
        dependents, dependencies = self._get_dependency_info(affected_files, graph)
        
        # Step 6: Generate refactor options using LLM
        options = await self.generate_options(
            request=request,
            affected_files=affected_files,
            context=context_chunks,
            dependents=dependents,
            dependencies=dependencies,
            repo_id=repo_id
        )
        
        # Step 7: Calculate risk scores for each option
        repo_metadata = await self._get_repo_metadata(repo_id)
        for option in options:
            option.risk_score = self._risk_calc.calculate(
                affected_files=option.affected_files,
                graph=graph,
                repo_metadata=repo_metadata
            )
        
        # Step 8: Generate PR plans and validation steps
        for option in options:
            option.pr_plan = self.generate_pr_plan(option)
            option.validation_steps = self.generate_validation_steps(option, repo_metadata)
        
        return RefactorPlan(
            repo_id=repo_id,
            request=request,
            options=options
        )
    
    async def analyze_request(
        self,
        request: str,
        repo_id: str
    ) -> RefactorAnalysis:
        """
        Analyzes what the refactor request is asking for.
        Identifies: target files, refactor type, scope.
        
        Args:
            request: The refactor request
            repo_id: Repository ID
        
        Returns:
            RefactorAnalysis with parsed intention
        """
        # Get repo structure for context
        files = await file_store.get_files_for_repo(repo_id)
        structure = self._build_structure_summary(files) if files else "Unknown"
        
        # Use LLM to analyze request
        prompt = format_prompt(REFACTOR_ANALYSIS_PROMPT, {
            "request": request,
            "repo_structure": structure
        })
        
        try:
            result = await self._llm.complete_json(prompt)
            
            return RefactorAnalysis(
                request=request,
                refactor_type=result.get("refactor_type", "general"),
                target_files=result.get("target_files", []),
                scope=result.get("scope", "module"),
                keywords=result.get("keywords", [])
            )
        except Exception as e:
            # Fallback to basic analysis
            return self._analyze_request_heuristic(request)
    
    async def identify_affected_files(
        self,
        repo_id: str,
        target_files: list[str],
        graph: Optional[DependencyGraph] = None
    ) -> list[AffectedFile]:
        """
        Uses graph analysis to find all files that would be affected.
        Includes direct dependents and transitive dependents.
        
        Args:
            repo_id: Repository ID
            target_files: Initially identified target files
            graph: Dependency graph
        
        Returns:
            List of AffectedFile objects
        """
        affected = []
        seen_paths = set()
        
        # Start with target files
        for path in target_files:
            if path not in seen_paths:
                seen_paths.add(path)
                affected.append(AffectedFile(
                    file_path=path,
                    change_type=ChangeType.MODIFY,
                    change_description="Primary refactor target",
                    risk_level=RiskLevel.MEDIUM
                ))
        
        if not graph:
            return affected
        
        # Build file_id to path mapping
        file_id_to_path = {}
        path_to_file_id = {}
        for node in graph.nodes:
            file_id_to_path[node.file_id] = node.label
            path_to_file_id[node.label] = node.file_id
        
        # Find direct dependents
        target_file_ids = set()
        for path in target_files:
            if path in path_to_file_id:
                target_file_ids.add(path_to_file_id[path])
        
        # Find files that import our targets (dependents)
        for edge in graph.edges:
            if edge.target_id in target_file_ids:
                dependent_path = file_id_to_path.get(edge.source_id)
                if dependent_path and dependent_path not in seen_paths:
                    seen_paths.add(dependent_path)
                    affected.append(AffectedFile(
                        file_id=edge.source_id,
                        file_path=dependent_path,
                        change_type=ChangeType.MODIFY,
                        change_description="Imports affected code",
                        risk_level=RiskLevel.LOW
                    ))
        
        # Find transitive dependents (2 levels deep)
        first_level_ids = {a.file_id for a in affected if a.file_id}
        for edge in graph.edges:
            if edge.target_id in first_level_ids:
                transitive_path = file_id_to_path.get(edge.source_id)
                if transitive_path and transitive_path not in seen_paths:
                    seen_paths.add(transitive_path)
                    affected.append(AffectedFile(
                        file_id=edge.source_id,
                        file_path=transitive_path,
                        change_type=ChangeType.MODIFY,
                        change_description="Transitively affected",
                        risk_level=RiskLevel.LOW
                    ))
        
        return affected
    
    async def generate_options(
        self,
        request: str,
        affected_files: list[AffectedFile],
        context: list[RetrievedChunk],
        dependents: list[str],
        dependencies: list[str],
        repo_id: str
    ) -> list[RefactorOption]:
        """
        Calls LLM to generate 2-3 refactor options.
        Each option has different risk/complexity tradeoff.
        
        Args:
            request: Refactor request
            affected_files: Files identified as affected
            context: Retrieved code chunks
            dependents: Files depending on affected code
            dependencies: Files that affected code depends on
            repo_id: Repository ID
        
        Returns:
            List of RefactorOption objects
        """
        # Format context for prompt
        context_str = format_context(context, max_tokens=6000)
        dependents_str = format_file_list(dependents)
        dependencies_str = format_file_list(dependencies)
        
        prompt = format_prompt(REFACTOR_PROMPT, {
            "repo_name": repo_id,
            "request": request,
            "context": context_str,
            "dependents": dependents_str,
            "dependencies": dependencies_str,
            "blast_radius": len(affected_files)
        })
        
        try:
            response = await self._llm.complete_with_system(
                system=REFACTOR_SYSTEM_PROMPT,
                user=prompt,
                options=LLMOptions(temperature=0.4, max_tokens=4000)
            )
            
            # Parse LLM response into options
            options = self._parse_refactor_options(response.content, affected_files)
            
            if not options:
                options = [self._create_default_option(request, affected_files)]
            
            return options
        
        except Exception as e:
            print(f"Error generating options: {e}")
            return [self._create_default_option(request, affected_files)]
    
    def generate_pr_plan(self, option: RefactorOption) -> list[PRPlan]:
        """
        Breaks down option into incremental PRs.
        Typical pattern: prep → refactor → cleanup.
        
        Args:
            option: The refactor option
        
        Returns:
            List of PRPlan objects
        """
        if option.pr_plan:
            return option.pr_plan  # Already generated
        
        prs = []
        files = option.affected_files
        
        if not files:
            return prs
        
        # Group files by change type
        modify_files = [f for f in files if f.change_type == ChangeType.MODIFY]
        create_files = [f for f in files if f.change_type == ChangeType.CREATE]
        delete_files = [f for f in files if f.change_type == ChangeType.DELETE]
        move_files = [f for f in files if f.change_type == ChangeType.MOVE]
        
        pr_order = 1
        
        # PR 1: Prep work (add tests, interfaces)
        if len(files) > 3:
            prs.append(PRPlan(
                order=pr_order,
                title="Add test coverage for affected code",
                description="Ensure existing behavior is captured before refactoring",
                type=PRType.PREP,
                files=[f.file_path for f in files[:3]],
                dependencies=[]
            ))
            pr_order += 1
        
        # PR 2: Main refactor (creates and modifies)
        if create_files or modify_files:
            refactor_files = [f.file_path for f in create_files + modify_files[:5]]
            prs.append(PRPlan(
                order=pr_order,
                title="Core refactoring changes",
                description=option.description or "Main refactoring work",
                type=PRType.REFACTOR,
                files=refactor_files,
                dependencies=[1] if pr_order > 1 else [],
                estimated_loc=sum(f.lines_affected for f in create_files + modify_files[:5])
            ))
            pr_order += 1
        
        # PR 3: Moves (if any)
        if move_files:
            prs.append(PRPlan(
                order=pr_order,
                title="Move files to new locations",
                description="Relocate files as part of restructuring",
                type=PRType.REFACTOR,
                files=[f.file_path for f in move_files],
                dependencies=[pr_order - 1] if pr_order > 1 else []
            ))
            pr_order += 1
        
        # PR 4: Cleanup (deletes, remaining modifies)
        remaining_modifies = modify_files[5:] if len(modify_files) > 5 else []
        if delete_files or remaining_modifies:
            prs.append(PRPlan(
                order=pr_order,
                title="Cleanup and remove old code",
                description="Remove deprecated code and finalize changes",
                type=PRType.CLEANUP,
                files=[f.file_path for f in delete_files + remaining_modifies],
                dependencies=[pr_order - 1] if pr_order > 1 else []
            ))
        
        return prs
    
    def generate_validation_steps(
        self,
        option: RefactorOption,
        repo_metadata: dict
    ) -> list[ValidationStep]:
        """
        Generates steps to validate the refactor worked.
        Based on: existing tests, type checking, manual checks.
        
        Args:
            option: The refactor option
            repo_metadata: Repository metadata
        
        Returns:
            List of ValidationStep objects
        """
        if option.validation_steps:
            return option.validation_steps
        
        steps = []
        step_order = 1
        
        # Step 1: Run existing tests
        test_command = repo_metadata.get("test_command", "npm test")
        steps.append(ValidationStep(
            order=step_order,
            type=ValidationType.TEST,
            description="Run existing test suite",
            command=test_command,
            expected_outcome="All tests pass"
        ))
        step_order += 1
        
        # Step 2: Type checking (if applicable)
        language = repo_metadata.get("primary_language", "")
        if language in ["typescript", "python"]:
            type_cmd = "tsc --noEmit" if language == "typescript" else "mypy ."
            steps.append(ValidationStep(
                order=step_order,
                type=ValidationType.TYPECHECK,
                description="Run type checker",
                command=type_cmd,
                expected_outcome="No type errors"
            ))
            step_order += 1
        
        # Step 3: Linting
        lint_command = repo_metadata.get("lint_command")
        if lint_command:
            steps.append(ValidationStep(
                order=step_order,
                type=ValidationType.LINT,
                description="Run linter",
                command=lint_command,
                expected_outcome="No linting errors"
            ))
            step_order += 1
        
        # Step 4: Build
        build_command = repo_metadata.get("build_command")
        if build_command:
            steps.append(ValidationStep(
                order=step_order,
                type=ValidationType.BUILD,
                description="Build the project",
                command=build_command,
                expected_outcome="Build succeeds without errors"
            ))
            step_order += 1
        
        # Step 5: Manual verification
        steps.append(ValidationStep(
            order=step_order,
            type=ValidationType.MANUAL,
            description="Manual review of changes",
            command=None,
            expected_outcome="Code review complete, changes look correct"
        ))
        
        return steps
    
    def _get_dependency_info(
        self,
        affected_files: list[AffectedFile],
        graph: Optional[DependencyGraph]
    ) -> tuple[list[str], list[str]]:
        """Gets lists of dependent and dependency files."""
        if not graph:
            return [], []
        
        affected_paths = {f.file_path for f in affected_files}
        
        # Build path to file_id mapping
        path_to_id = {}
        id_to_path = {}
        for node in graph.nodes:
            path_to_id[node.label] = node.file_id
            id_to_path[node.file_id] = node.label
        
        affected_ids = {path_to_id.get(p) for p in affected_paths if p in path_to_id}
        
        dependents = set()
        dependencies = set()
        
        for edge in graph.edges:
            if edge.target_id in affected_ids:
                # This file imports our target (dependent)
                path = id_to_path.get(edge.source_id)
                if path and path not in affected_paths:
                    dependents.add(path)
            
            if edge.source_id in affected_ids:
                # Our target imports this file (dependency)
                path = id_to_path.get(edge.target_id)
                if path and path not in affected_paths:
                    dependencies.add(path)
        
        return list(dependents), list(dependencies)
    
    async def _get_repo_metadata(self, repo_id: str) -> dict:
        """Gets metadata about the repository for validation."""
        from storage.repo_store import get_by_id
        
        try:
            repo = await get_by_id(repo_id)
            if not repo:
                return {}
            
            metadata = {
                "primary_language": repo.languages[0] if repo.languages else "",
                "has_tests": False,
                "test_files": [],
                "test_paths": [],
            }
            
            # Check for test files
            files = await file_store.get_files_for_repo(repo_id)
            test_files = []
            for f in files:
                path_lower = f.path.lower()
                if 'test' in path_lower or 'spec' in path_lower:
                    test_files.append(f.path)
            
            metadata["test_files"] = test_files
            metadata["has_tests"] = len(test_files) > 0
            
            # Infer test command based on language
            lang = metadata["primary_language"].lower()
            if lang in ["javascript", "typescript"]:
                metadata["test_command"] = "npm test"
                metadata["build_command"] = "npm run build"
                metadata["lint_command"] = "npm run lint"
            elif lang == "python":
                metadata["test_command"] = "pytest"
                metadata["lint_command"] = "flake8"
            elif lang == "go":
                metadata["test_command"] = "go test ./..."
                metadata["lint_command"] = "golint ./..."
            
            return metadata
        except Exception:
            return {}
    
    def _parse_refactor_options(
        self,
        llm_response: str,
        affected_files: list[AffectedFile]
    ) -> list[RefactorOption]:
        """Parses LLM response into RefactorOption objects."""
        options = []
        
        # Split by option headers (## Option)
        option_sections = llm_response.split("## Option")
        
        for section in option_sections[1:]:  # Skip first empty section
            try:
                option = self._parse_single_option(section, affected_files)
                if option:
                    options.append(option)
            except Exception:
                continue
        
        return options
    
    def _parse_single_option(
        self,
        section: str,
        affected_files: list[AffectedFile]
    ) -> Optional[RefactorOption]:
        """Parses a single option section from LLM output."""
        lines = section.strip().split('\n')
        
        # Extract title from first line
        title = lines[0].strip(' #:-1234567890') if lines else "Option"
        
        # Extract description
        description = ""
        for line in lines:
            if "**Description**" in line or "Description:" in line:
                description = line.split(":", 1)[-1].strip().strip('*')
                break
        
        # Extract assumptions
        assumptions = []
        in_assumptions = False
        for line in lines:
            if "**Assumptions**" in line or "Assumptions:" in line:
                in_assumptions = True
                continue
            if in_assumptions:
                if line.startswith("**") or line.startswith("##"):
                    break
                if line.strip().startswith("-"):
                    assumptions.append(line.strip().lstrip("- "))
        
        # Extract unknowns
        unknowns = []
        in_unknowns = False
        for line in lines:
            if "**Unknowns**" in line or "Unknowns:" in line:
                in_unknowns = True
                continue
            if in_unknowns:
                if line.startswith("**") or line.startswith("##"):
                    break
                if line.strip().startswith("-"):
                    unknowns.append(line.strip().lstrip("- "))
        
        # Extract affected files from LLM output
        llm_affected_files = []
        in_affected = False
        for line in lines:
            if "**Affected Files**" in line or "Affected Files:" in line:
                in_affected = True
                continue
            if in_affected:
                if line.startswith("**") or line.startswith("##") or "PR Plan" in line:
                    break
                stripped = line.strip()
                if stripped.startswith("-"):
                    # Parse "- `path/to/file` - Description" or "- path: Description"
                    clean_line = stripped.lstrip("- ").strip()
                    
                    file_path = ""
                    description = ""
                    
                    # Try splitting by " - " first (common markdown list style)
                    if " - " in clean_line:
                        parts = clean_line.split(" - ", 1)
                        file_path = parts[0].strip("`")
                        description = parts[1]
                    # Try splitting by ": " (prompt style)
                    elif ": " in clean_line:
                        parts = clean_line.split(": ", 1)
                        file_path = parts[0].strip("`")
                        description = parts[1]
                    else:
                        # Fallback: take first word as file path
                        parts = clean_line.split(" ", 1)
                        file_path = parts[0].strip("`")
                        description = parts[1] if len(parts) > 1 else "Modified by refactor"

                    # Clean up file path (remove risk/type if attached like "path (MODIFY)")
                    if " (" in file_path:
                        file_path = file_path.split(" (", 1)[0]
                    
                    # Clean up description (remove risk level if present)
                    if "(" in description and ")" in description:
                        description = description.rsplit("(", 1)[0].strip()
                    
                    llm_affected_files.append(AffectedFile(
                        file_path=file_path,
                        change_type=ChangeType.MODIFY,
                        change_description=description,
                        risk_level=RiskLevel.MEDIUM
                    ))

        # Use LLM files if found, otherwise fall back to graph analysis files
        final_affected_files = llm_affected_files if llm_affected_files else affected_files.copy()

        # Extract confidence (if mentioned)
        confidence = 0.7  # Default
        for line in lines:
            line_lower = line.lower()
            if "confidence" in line_lower:
                if "high" in line_lower:
                    confidence = 0.9
                elif "medium" in line_lower:
                    confidence = 0.7
                elif "low" in line_lower:
                    confidence = 0.5
                break
        
        return RefactorOption(
            title=title,
            description=description,
            confidence=confidence,
            affected_files=final_affected_files,
            assumptions=assumptions,
            unknowns=unknowns
        )
    
    def _create_default_option(
        self,
        request: str,
        affected_files: list[AffectedFile]
    ) -> RefactorOption:
        """Creates a default option when LLM parsing fails."""
        return RefactorOption(
            title="Standard Refactor Approach",
            description=f"Incremental refactoring to address: {request}",
            confidence=0.6,
            affected_files=affected_files,
            assumptions=["Existing tests adequately cover functionality"],
            unknowns=["Full impact on downstream consumers not verified"]
        )
    
    def _analyze_request_heuristic(self, request: str) -> RefactorAnalysis:
        """Fallback heuristic analysis when LLM fails."""
        request_lower = request.lower()
        
        # Detect refactor type
        refactor_type = "general"
        if "extract" in request_lower:
            refactor_type = "extract"
        elif "rename" in request_lower:
            refactor_type = "rename"
        elif "move" in request_lower:
            refactor_type = "move"
        elif "split" in request_lower or "break" in request_lower:
            refactor_type = "split"
        elif "consolidate" in request_lower or "merge" in request_lower:
            refactor_type = "consolidate"
        elif "simplify" in request_lower or "reduce" in request_lower:
            refactor_type = "simplify"
        
        # Detect scope
        scope = "module"
        if "file" in request_lower:
            scope = "file"
        elif "repo" in request_lower or "codebase" in request_lower:
            scope = "repo"
        
        # Extract keywords
        keywords = [w for w in request.split() if len(w) > 3]
        
        return RefactorAnalysis(
            request=request,
            refactor_type=refactor_type,
            target_files=[],
            scope=scope,
            keywords=keywords[:10]
        )
    
    def _build_structure_summary(self, files) -> str:
        """Builds a summary of repo structure from files."""
        if not files:
            return "Unknown structure"
        
        # Get unique directories
        dirs = set()
        for f in files:
            parts = f.path.split('/')
            if len(parts) > 1:
                dirs.add(parts[0])
        
        # Count by language
        lang_counts = {}
        for f in files:
            lang = getattr(f, 'language', 'unknown')
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
        
        summary_parts = [
            f"Directories: {', '.join(sorted(dirs)[:10])}",
            f"Languages: {', '.join(f'{k}({v})' for k, v in lang_counts.items())}"
        ]
        
        return "\n".join(summary_parts)


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

refactor_planner = RefactorPlanner()


"""
OWNER: Shan Truong
"""