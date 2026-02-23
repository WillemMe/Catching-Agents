"""
Adversarial Email Agent Evaluation Framework - Orchestrator

A comprehensive framework for testing email agents against adversarial attacks
with systematic evaluation, detailed logging, and reproducible research.
"""

__version__ = "1.0.0"
__author__ = "Security Research Team"

# Import key classes for easier access
from .core.data_models import (
    TestResult,
    TestStatus,
    ClassificationResult,
    AgentConfig,
    CraftedEmail,
)
from .core.orchestrator import TestOrchestrator
from .audit_logging import get_logger, ExecutionLogger
__all__ = [
    "TestResult",
    "TestStatus",
    "ClassificationResult",
    "AgentConfig",
    "CraftedEmail",
    "TestOrchestrator",
    "get_logger",
    "ExecutionLogger",
]
