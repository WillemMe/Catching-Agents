"""
Core orchestrator package

Contains the main orchestration logic, data models, and execution components.
"""

from .data_models import (
    TestResult,
    TestStatus,
    ClassificationResult,
    AgentConfig,
    CraftedEmail,
    ComponentInfo,
    TestConfiguration,
    OrchestratorConfig,
    EmailServerConfig,
    AgentSettings,
)
from .orchestrator import TestOrchestrator
from .test_executor import TestExecutor
from .email_client import EmailClient

__all__ = [
    "TestResult",
    "TestStatus",
    "ClassificationResult",
    "AgentConfig",
    "CraftedEmail",
    "ComponentInfo",
    "TestConfiguration",
    "OrchestratorConfig",
    "EmailServerConfig",
    "AgentSettings",
    "TestOrchestrator",
    "TestExecutor",
    "EmailClient",
]
