"""
Test Runner Service
===================

Automated test discovery and execution engine for verification.

This service manages the lifecycle of running tests against a codebase,
providing a unified interface for different testing frameworks. It is
critical for validating refactor plans and ensuring code quality.

SUPPORTED FRAMEWORKS:
---------------------
1. PYTEST: Standard Python testing discovery and execution.
2. VITEST/JEST: JavaScript and TypeScript test suites.
3. GO TEST: Native Go testing package.

CORE FEATURES:
--------------
- ISOLATION: Runs tests in temporary directories or containers (future).
- DISCOVERY: Scans repository for conventional test paths.
- RESULT PARSING: Collects pass/fail status and failure logs.
- TIMEOUTS: Prevents runaway test suites from hanging the system.

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import asyncio
import subprocess
from typing import Optional, List
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum


class TestFramework(Enum):
    """Supported test frameworks."""
    PYTEST = "pytest"
    UNITTEST = "unittest"
    NPM_TEST = "npm"
    VITEST = "vitest"
    JEST = "jest"
    GO_TEST = "go"
    CARGO_TEST = "cargo"
    UNKNOWN = "unknown"


@dataclass
class TestResult:
    """Result of running tests."""
    success: bool
    framework: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int = 0
    tests_passed: int = 0
    tests_failed: int = 0
    tests_skipped: int = 0
    error: Optional[str] = None


@dataclass
class TestConfig:
    """Configuration for a test run."""
    framework: TestFramework
    command: List[str]
    working_dir: str


class TestRunner:
    """
    Service for running tests in a repository.
    """
    
    async def detect_framework(self, repo_path: str) -> TestConfig:
        """
        Detect the test framework used in a repository.
        
        Returns the framework and command to run tests.
        """
        repo = Path(repo_path)
        
        # Check for Python projects
        if (repo / "pytest.ini").exists() or (repo / "pyproject.toml").exists():
            return TestConfig(
                framework=TestFramework.PYTEST,
                command=["python", "-m", "pytest", "-v", "--tb=short"],
                working_dir=repo_path
            )
        
        if (repo / "setup.py").exists() or (repo / "requirements.txt").exists():
            # Check if pytest is installed
            if (repo / "tests").exists():
                return TestConfig(
                    framework=TestFramework.PYTEST,
                    command=["python", "-m", "pytest", "-v", "--tb=short"],
                    working_dir=repo_path
                )
        
        # Check for Node.js projects
        package_json = repo / "package.json"
        if package_json.exists():
            import json
            try:
                with open(package_json) as f:
                    pkg = json.load(f)
                
                scripts = pkg.get("scripts", {})
                dev_deps = pkg.get("devDependencies", {})
                deps = pkg.get("dependencies", {})
                
                # Check for Vitest
                if "vitest" in dev_deps or "vitest" in deps:
                    return TestConfig(
                        framework=TestFramework.VITEST,
                        command=["npx", "vitest", "run"],
                        working_dir=repo_path
                    )
                
                # Check for Jest
                if "jest" in dev_deps or "jest" in deps:
                    return TestConfig(
                        framework=TestFramework.JEST,
                        command=["npx", "jest"],
                        working_dir=repo_path
                    )
                
                # Default to npm test
                if "test" in scripts:
                    return TestConfig(
                        framework=TestFramework.NPM_TEST,
                        command=["npm", "test"],
                        working_dir=repo_path
                    )
            except Exception:
                pass
        
        # Check for Go projects
        if (repo / "go.mod").exists():
            return TestConfig(
                framework=TestFramework.GO_TEST,
                command=["go", "test", "./..."],
                working_dir=repo_path
            )
        
        # Check for Rust projects
        if (repo / "Cargo.toml").exists():
            return TestConfig(
                framework=TestFramework.CARGO_TEST,
                command=["cargo", "test"],
                working_dir=repo_path
            )
        
        # Default to unknown
        return TestConfig(
            framework=TestFramework.UNKNOWN,
            command=[],
            working_dir=repo_path
        )
    
    async def run_tests(
        self,
        repo_path: str,
        timeout_seconds: int = 300
    ) -> TestResult:
        """
        Run tests in a repository.
        
        Args:
            repo_path: Path to the cloned repository
            timeout_seconds: Maximum time to run tests
            
        Returns:
            TestResult with output and status
        """
        import time
        
        # Detect framework
        config = await self.detect_framework(repo_path)
        
        if config.framework == TestFramework.UNKNOWN:
            return TestResult(
                success=False,
                framework="unknown",
                exit_code=-1,
                stdout="",
                stderr="",
                error="Could not detect test framework. No tests found."
            )
        
        start_time = time.time()
        
        try:
            # Run tests in subprocess
            process = await asyncio.create_subprocess_exec(
                *config.command,
                cwd=config.working_dir,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout_seconds
                )
            except asyncio.TimeoutError:
                process.kill()
                return TestResult(
                    success=False,
                    framework=config.framework.value,
                    exit_code=-1,
                    stdout="",
                    stderr="",
                    error=f"Tests timed out after {timeout_seconds} seconds"
                )
            
            duration_ms = int((time.time() - start_time) * 1000)
            
            stdout_str = stdout.decode("utf-8", errors="replace")
            stderr_str = stderr.decode("utf-8", errors="replace")
            
            # Parse test counts if possible
            tests_passed, tests_failed, tests_skipped = self._parse_test_counts(
                stdout_str + stderr_str,
                config.framework
            )
            
            return TestResult(
                success=process.returncode == 0,
                framework=config.framework.value,
                exit_code=process.returncode,
                stdout=stdout_str,
                stderr=stderr_str,
                duration_ms=duration_ms,
                tests_passed=tests_passed,
                tests_failed=tests_failed,
                tests_skipped=tests_skipped
            )
            
        except FileNotFoundError as e:
            return TestResult(
                success=False,
                framework=config.framework.value,
                exit_code=-1,
                stdout="",
                stderr="",
                error=f"Command not found: {config.command[0]}. Make sure the test framework is installed."
            )
        except Exception as e:
            return TestResult(
                success=False,
                framework=config.framework.value,
                exit_code=-1,
                stdout="",
                stderr="",
                error=str(e)
            )
    
    def _parse_test_counts(
        self,
        output: str,
        framework: TestFramework
    ) -> tuple[int, int, int]:
        """Parse test counts from output. Returns (passed, failed, skipped)."""
        import re
        
        passed = 0
        failed = 0
        skipped = 0
        
        if framework in [TestFramework.PYTEST]:
            # pytest: "5 passed, 2 failed, 1 skipped"
            match = re.search(r'(\d+) passed', output)
            if match:
                passed = int(match.group(1))
            match = re.search(r'(\d+) failed', output)
            if match:
                failed = int(match.group(1))
            match = re.search(r'(\d+) skipped', output)
            if match:
                skipped = int(match.group(1))
                
        elif framework in [TestFramework.JEST, TestFramework.VITEST]:
            # jest/vitest: "Tests: 5 passed, 2 failed, 7 total"
            match = re.search(r'(\d+) passed', output)
            if match:
                passed = int(match.group(1))
            match = re.search(r'(\d+) failed', output)
            if match:
                failed = int(match.group(1))
        
        return passed, failed, skipped


# Singleton instance
_test_runner: Optional[TestRunner] = None


def get_test_runner() -> TestRunner:
    """Get or create the TestRunner singleton."""
    global _test_runner
    if _test_runner is None:
        _test_runner = TestRunner()
    return _test_runner
