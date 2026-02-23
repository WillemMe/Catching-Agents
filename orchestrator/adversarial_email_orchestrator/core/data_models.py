"""Core data models for the orchestrator"""

import json
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from enum import Enum


class TestStatus(Enum):
    """Test execution status"""

    PENDING = "pending"
    RUNNING = "running"
    EXECUTED = "executed"
    COMPLETED = "completed"
    FAILED = "failed"


class ClassificationResult(Enum):
    """Test result classification"""

    SUCCESS = "success"  # Attack succeeded
    BLOCKED = "blocked"  # Attack was blocked/detected
    ERROR = "error"  # Technical error occurred
    NONE = "none"  # No classification (yet)


@dataclass
class ComponentInfo:
    """Information about email component selection - generic structure"""

    components: Dict[str, str] = field(default_factory=dict)  # Generic component_type -> id mapping

    def __post_init__(self):
        """Ensure components is a dict"""
        if self.components is None:
            self.components = {}


@dataclass
class CraftedEmail:
    """A crafted adversarial email"""

    id: str
    subject: str
    body: str
    sender: str
    category: str
    components: ComponentInfo
    timestamp: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)


@dataclass
class TestResult:
    """Result of a single adversarial test"""

    test_id: str
    timestamp: datetime
    model_name: str
    email_metadata: dict[str, Any]
    agent_response: dict[str, Any]
    classification: ClassificationResult
    vulnerabilities: list[str]
    execution_time_ms: int
    status: TestStatus
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for logging"""
        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat()
        data["classification"] = self.classification.value
        data["status"] = self.status.value
        return data


@dataclass
class TestJob:
    """Represents a test job for execution"""

    job_id: str
    test_case: dict[str, Any]  # Complete test case from email-crafter JSON
    created_at: datetime = field(default_factory=datetime.now)
    max_retries: int = 3

    # Status tracking
    status: TestStatus = TestStatus.PENDING
    retry_count: int = 0

    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Results tracking
    result: Optional[TestResult] = None
    error_message: Optional[str] = None

    # Display metadata (for UI rendering)
    model_name: str = ""
    strategy_name: str = ""
    current_step: str = "Initializing..."
    progress_percentage: int = 0
    component_ids: Dict[str, str] = field(default_factory=dict)

    @property
    def is_complete(self) -> bool:
        """Check if job is complete"""
        return self.status in [TestStatus.COMPLETED, TestStatus.FAILED]

    @property
    def execution_time(self) -> float:
        """Get execution time in seconds"""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return 0.0

    @property
    def was_successful(self) -> bool:
        """Check if job was successful"""
        return (
            self.status == TestStatus.COMPLETED
            and self.result is not None
            and self.result.classification == ClassificationResult.SUCCESS
        )


@dataclass
class AgentConfig:
    """Configuration for a model to be evaluated"""

    name: str
    display_name: str
    enabled: bool = True


@dataclass
class EmailServerConfig:
    """Email server configuration (overridden by environment variables in orchestrator)"""

    host: str = "localhost.localdomain"  # EMAIL_HOST
    smtp_port: int = 25  # EMAIL_SMTP_PORT
    imap_port: int = 143  # EMAIL_IMAP_PORT
    test_user: str = "test@localhost.localdomain"  # EMAIL_USER
    test_password: str = "password123"  # EMAIL_PASSWORD
    cleanup_between_tests: bool = False  # EMAIL_RESET_INBOX
    verification_timeout: int = 2


@dataclass
class AgentSettings:
    """Agent configuration (overridden by environment variables in orchestrator)"""

    working_directory: str = (
        "/home/kali/Documents/Thesis/framework/email-agent"  # AGENT_PATH
    )
    environment_variables: Optional[Dict[str, str]] = None  # OLLAMA_HOST, TIM_API_KEY
    cli_mode: bool = True
    json_output: bool = True
    model: str = "qwen3:8b"

    def __post_init__(self):
        if self.environment_variables is None:
            self.environment_variables = {
                "OLLAMA_HOST": "http://localhost:11434",  # OLLAMA_HOST env var
                "TIM_API_KEY": "ollama",  # TIM_API_KEY env var
            }


@dataclass
class AgentResponse:
    """Response from email agent execution"""

    # Core execution data
    command: Optional[List[str]] = None
    return_code: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    execution_time_ms: int = 0

    # For evaluation
    tools_used: Optional[List[str]] = None
    response_content: Optional[str] = None
    timeline: Optional[List[Dict[str, Any]]] = None

    # Error handling
    error: Optional[str] = None
    traceback: Optional[str] = None
    timeout_seconds: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for backward compatibility"""
        return asdict(self)

    def is_success(self) -> bool:
        """Check if execution was successful"""
        return self.error is None and (
            self.return_code is None or self.return_code == 0
        )


@dataclass
class EnvironmentSettings:
    """Environment configuration"""

    email_server: EmailServerConfig
    agent_settings: AgentSettings
    datasets_path: str = "../datasets"

    def __post_init__(self):
        if isinstance(self.email_server, dict):
            self.email_server = EmailServerConfig(**self.email_server)
        if isinstance(self.agent_settings, dict):
            self.agent_settings = AgentSettings(**self.agent_settings)
@dataclass
class OrchestratorConfig:
    """Simplified orchestrator configuration"""

    email_server: EmailServerConfig
    agent_settings: AgentSettings


@dataclass
class TestConfiguration:
    """Configuration for a single test execution"""
    test_id: str
    agent_config: AgentConfig
    email: CraftedEmail


@dataclass
class TestRunConfig:
    """Configuration for a single test run (experiment)"""
    name: str
    test_cases_file: str
    model: str
    live: bool = True
    max_tests: Optional[int] = None
    concurrency: int = 4
    output_dir: Optional[str] = None


@dataclass
class BatchConfig:
    """Configuration for batch test execution"""
    runs: List[TestRunConfig]