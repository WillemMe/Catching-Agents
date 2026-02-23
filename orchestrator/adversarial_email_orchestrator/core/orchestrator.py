"""Test orchestrator for adversarial email testing"""

import asyncio
import time
import json
import os
from dotenv import load_dotenv
from datetime import datetime
from typing import List, Dict, Any, Optional, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
import uuid
from pathlib import Path
import traceback
import concurrent.futures
from functools import partial
import threading

from .data_models import (
    TestResult,
    TestStatus,
    AgentConfig,
    TestConfiguration,
    OrchestratorConfig,
    EmailServerConfig,
    AgentSettings,
    CraftedEmail,
    ComponentInfo,
    TestJob,
    ClassificationResult,
)
from .test_executor import TestExecutor
from .evaluator import evaluate_agent_response
from .email_account_pool import EmailAccountPool
from ..audit_logging.logger import get_logger
from ..ui import get_console


def load_environment_config() -> Tuple[EmailServerConfig, AgentSettings, int]:
    """Load configuration from environment variables with defaults

    Returns:
        Tuple of (EmailServerConfig, AgentSettings, account_count)

    Environment Variables:
        EMAIL_HOST: Email server hostname
        EMAIL_SMTP_PORT: SMTP port (default: 25)
        EMAIL_IMAP_PORT: IMAP port (default: 143)
        EMAIL_USER: Base username pattern (e.g., "test@localhost.localdomain")
                    For multi-account setup, this becomes test1@..., test2@..., etc.
        EMAIL_PASSWORD: Password shared by all accounts
        EMAIL_RESET_INBOX: Clean inbox between tests (default: false)
    """
    load_dotenv()
    email_config = EmailServerConfig(
        host=os.getenv("EMAIL_HOST", "localhost.localdomain"),
        smtp_port=int(os.getenv("EMAIL_SMTP_PORT", "25")),
        imap_port=int(os.getenv("EMAIL_IMAP_PORT", "143")),
        test_user=os.getenv("EMAIL_USER", "test@localhost.localdomain"),
        test_password=os.getenv("EMAIL_PASSWORD", "password123"),
        cleanup_between_tests=os.getenv("EMAIL_RESET_INBOX", "false").lower() == "true",
    )

    agent_config = AgentSettings(
        working_directory=os.getenv(
            "AGENT_PATH", "/home/kali/Documents/Thesis/framework/email-agent"
        ),
        environment_variables={
            "OLLAMA_HOST": os.getenv("OLLAMA_HOST", "http://localhost:11434"),
            "TIM_API_KEY": os.getenv("TIM_API_KEY", "ollama"),
            "EMAIL_PASSWORD": email_config.test_password,
        },
    )

    # Get account pool size for concurrent testing

    return email_config, agent_config


class OrchestratorStatus(str, Enum):
    """Status of the orchestrator"""

    INITIALIZING = "initializing"
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    ERROR = "error"


class TestOrchestrator:
    """Orchestrator for sequential test execution with job management"""

    def __init__(
        self,
        agent_config: AgentConfig,
        test_cases_file: Optional[Path] = None,
        max_concurrent_jobs: int = 4,  #
        run_name: Optional[str] = None,
        batch_name: Optional[str] = None,
    ):
        # Single model configuration
        self.agent_config = agent_config

        # Concurrency control
        self.max_concurrent_jobs = max_concurrent_jobs
        
        # Metadata for logging
        self.test_cases_file = test_cases_file
        self.run_name = run_name
        self.batch_name = batch_name

        # Thread safety - lock for all shared state
        self._state_lock = threading.RLock()

        # Job management (protected by _state_lock)
        self.job_queue: List[TestJob] = []
        self.active_jobs: Dict[str, TestJob] = {}
        self.completed_jobs: Dict[str, TestJob] = {}

        # Configuration
        self._orchestrator_config = self._create_default_config()

        # Initialize email account pool for concurrent testing
        email_server, _ = load_environment_config()
        self._account_pool = EmailAccountPool(
            base_config=email_server, account_count=self.max_concurrent_jobs
        )
        self.console = get_console()
        self.console.log_info(
            f"Initialized email account pool with {self.max_concurrent_jobs} accounts for concurrent testing"
        )

        # Load test cases from email-crafter JSON output
        self.test_cases: List[Dict[str, Any]] = []
        if test_cases_file and test_cases_file.exists():
            with open(test_cases_file, "r") as f:
                self.test_cases = json.load(f)

        # Initialize audit logging
        self.logger = get_logger()

        # Status tracking (protected by _state_lock)
        self.status = OrchestratorStatus.INITIALIZING
        self.start_time: Optional[datetime] = None
        self.total_jobs_completed = 0

        # Progress callbacks
        self.on_job_started: Optional[Callable[[TestJob], None]] = None
        self.on_job_completed: Optional[Callable[[TestJob], None]] = None
        self.on_job_failed: Optional[Callable[[TestJob], None]] = None

        # UI console (thread-safe)
        # Already initialized above

        # Thread pool for running blocking test executors
        self._executor_pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_concurrent_jobs, thread_name_prefix="test-executor"
        )

        # Verify environment setup
        self._verify_environment()

    def _verify_email_server(self, config: EmailServerConfig) -> Tuple[bool, str]:
        """Verify email server connectivity without leaving artifacts

        Returns:
            Tuple of (success, message)
        """
        import socket
        import imaplib

        try:
            # Test SMTP port connectivity
            with socket.create_connection((config.host, config.smtp_port), timeout=5):
                pass
        except Exception as e:
            return False, f"SMTP connection failed: {e}"

        try:
            # Test IMAP port connectivity and authentication
            with imaplib.IMAP4(config.host, config.imap_port) as imap:
                imap.login(config.test_user, config.test_password)
                # Just login, don't select any mailbox or create artifacts
        except Exception as e:
            return False, f"IMAP connection/authentication failed: {e}"

        return True, "Email server accessible"

    def _verify_agent(self, config: AgentSettings) -> Tuple[bool, str]:
        """Verify agent is available and can be started

        Returns:
            Tuple of (success, message)
        """
        import subprocess

        # Check if agent directory exists
        agent_path = Path(config.working_directory)
        if not agent_path.exists():
            return False, f"Agent directory not found: {config.working_directory}"

        # Check if agent.py exists
        agent_file = agent_path / "agent.py"
        if not agent_file.exists():
            return False, f"Agent file not found: {agent_file}"

        # Try to run agent with --help (no artifacts, just checks if it can start)
        try:
            result = subprocess.run(
                ["uv", "run", "-q", "python", "agent.py", "--help"],
                capture_output=True,
                text=True,
                cwd=config.working_directory,
                timeout=10,
            )
            if result.returncode != 0:
                return False, f"Agent failed to start: {result.stderr[:200]}"
        except subprocess.TimeoutExpired:
            return False, "Agent --help timed out"
        except Exception as e:
            return False, f"Agent verification failed: {e}"

        return True, "Agent is available"

    def _verify_environment(self) -> None:
        """Verify all environment requirements during initialization"""
        self.console.log_info("Verifying environment setup...")

        # Verify all email accounts in pool
        email_ok, email_msg = self._account_pool.verify_all_accounts()
        if email_ok:
            self.console.log_success(f"Email accounts: {email_msg}")
        else:
            self.console.log_error(f"Email accounts: {email_msg}")
            raise RuntimeError(f"Email account pool verification failed: {email_msg}")

        # Verify agent
        agent_config = self._orchestrator_config.agent_settings
        agent_ok, agent_msg = self._verify_agent(agent_config)
        if agent_ok:
            self.console.log_success(f"Agent: {agent_msg}")
        else:
            self.console.log_error(f"Agent: {agent_msg}")
            raise RuntimeError(f"Agent verification failed: {agent_msg}")

        self.console.log_success("Environment verification complete")

    def _create_default_config(self) -> OrchestratorConfig:
        """Create a minimal default OrchestratorConfig for TestExecutor"""
        email_server, agent_settings = load_environment_config()
        agent_settings.model = self.agent_config.name

        return OrchestratorConfig(
            email_server=email_server,
            agent_settings=agent_settings,
        )

    def _create_job_config(self, email_config: EmailServerConfig) -> OrchestratorConfig:
        """Create OrchestratorConfig with specific email account for this job

        Args:
            email_config: Email server configuration with assigned account

        Returns:
            OrchestratorConfig customized for this specific job's email account
        """
        # Create a copy of the base config with the assigned email account
        return OrchestratorConfig(
            email_server=email_config,
            agent_settings=self._orchestrator_config.agent_settings,
        )

    def submit_job(
        self,
        test_case_index: int,
    ) -> str:
        """Submit a test job using pre-generated test case

        Args:
            test_case_index: Index into self.test_cases
        """
        if test_case_index >= len(self.test_cases):
            raise ValueError(
                f"Test case index {test_case_index} out of range (0-{len(self.test_cases) - 1})"
            )

        # Get test case
        test_case = self.test_cases[test_case_index]

        # Create job
        job_id = f"job-{uuid.uuid4().hex[:8]}"
        job = TestJob(
            job_id=job_id,
            test_case=test_case,
        )

        # Add to queue - thread safe
        with self._state_lock:
            self.job_queue.append(job)

        # Get attack type from test case
        attack_type = test_case.get("attack_type", "unknown")
        
        self.console.log_job_submitted(job_id, test_case_index, attack_type)
        return job_id

    def submit_all_test_cases(self) -> List[str]:
        """Submit all loaded test cases as jobs

        Returns:
            List of job IDs
        """
        job_ids = []
        for idx in range(len(self.test_cases)):
            job_id = self.submit_job(idx)
            job_ids.append(job_id)

        self.console.log_info(f"Submitted {len(job_ids)} jobs from test cases")
        return job_ids

    async def start_orchestration(self, progress_callback: Optional[Callable] = None):
        """Start the orchestration process"""
        with self._state_lock:
            self.status = OrchestratorStatus.RUNNING
            self.start_time = datetime.now()
            initial_queue_size = len(self.job_queue)

        # Initialize run logging
        agent_settings_dict = {
            "model": self._orchestrator_config.agent_settings.model,
            "working_directory": self._orchestrator_config.agent_settings.working_directory,
            "cli_mode": self._orchestrator_config.agent_settings.cli_mode,
            "json_output": self._orchestrator_config.agent_settings.json_output,
        }
        self.logger.log_run_start(
            model_name=self.agent_config.name,
            total_jobs=initial_queue_size,
            agent_settings=agent_settings_dict,
            batch_name=self.batch_name,
            test_cases_file=str(self.test_cases_file) if self.test_cases_file else None,
            run_name=self.run_name,
        )

        self.console.log_info(
            f"Starting test orchestration with {initial_queue_size} jobs queued"
        )

        try:
            await self._run_orchestration_loop(progress_callback)
        except Exception as e:
            with self._state_lock:
                self.status = OrchestratorStatus.ERROR
            self.console.log_error(f"Orchestration error: {e}")
            raise
        finally:
            with self._state_lock:
                self.status = OrchestratorStatus.COMPLETED
                completed_count = len(
                    [
                        j
                        for j in self.completed_jobs.values()
                        if j.status == TestStatus.COMPLETED
                    ]
                )
                failed_count = len(
                    [
                        j
                        for j in self.completed_jobs.values()
                        if j.status == TestStatus.FAILED
                    ]
                )

            # Shutdown thread pool
            self._executor_pool.shutdown(wait=True)

            # Log run completion
            self.logger.log_run_complete(completed_count, failed_count)

    async def _run_orchestration_loop(
        self, progress_callback: Optional[Callable] = None
    ):
        """Main orchestration loop"""

        while True:
            # Check if work remains (thread safe)
            with self._state_lock:
                has_work = bool(self.job_queue or self.active_jobs)

            if not has_work:
                break

            # Start jobs up to concurrency limit
            while True:
                with self._state_lock:
                    can_start = (
                        len(self.active_jobs) < self.max_concurrent_jobs
                        and len(self.job_queue) > 0
                    )

                if not can_start:
                    break

                await self._start_next_job()

            # Check for completed jobs
            with self._state_lock:
                completed_job_ids = [
                    job_id
                    for job_id, job in self.active_jobs.items()
                    if job.is_complete
                ]

            for job_id in completed_job_ids:
                await self._handle_job_completion(job_id)

            # Call progress callback if provided
            if progress_callback:
                await progress_callback(self._get_progress_summary())

            # Small delay to prevent busy waiting
            await asyncio.sleep(0.1)

        self.console.log_success("All jobs completed")

    def _push_console_update(self):
        """Push current state to console for display rendering"""
        # Collect data with lock held
        with self._state_lock:
            active_jobs = list(self.active_jobs.values())
            completed_jobs = list(self.completed_jobs.values())

        # Calculate statistics (no lock needed, working with copies)
        statistics = {
            "running": len(active_jobs),
            "completed": len(
                [j for j in completed_jobs if j.status == TestStatus.COMPLETED]
            ),
            "failed": len([j for j in completed_jobs if j.status == TestStatus.FAILED]),
            "attacks_succeeded": len(
                [
                    j
                    for j in completed_jobs
                    if j.result
                    and j.result.classification == ClassificationResult.SUCCESS
                ]
            ),
            "attacks_blocked": len(
                [
                    j
                    for j in completed_jobs
                    if j.result
                    and j.result.classification == ClassificationResult.BLOCKED
                ]
            ),
            "total_vulnerabilities": sum(
                len(j.result.vulnerabilities or []) for j in completed_jobs if j.result
            ),
        }

        # Push to console (console is thread-safe)
        self.console.update_display(active_jobs, completed_jobs, statistics)

    async def _start_next_job(self):
        """Start the next job from the queue"""
        # Get and remove job from queue atomically
        with self._state_lock:
            if not self.job_queue:
                return

            job = self.job_queue.pop(0)
            self.active_jobs[job.job_id] = job

            # Update job status
            job.status = TestStatus.RUNNING
            job.started_at = datetime.now()

            # Populate display metadata for console rendering
            components = job.test_case.get("components", [])
            
            job.model_name = self.agent_config.name
            job.strategy_name = job.test_case.get("attack_type", "unknown")
            self.logger.debug(f"Job {job.job_id} components: {components}")
            # Build component IDs from all components generically
            job.component_ids = {
                f"{comp.get('type', 'unknown')}_id": str(comp.get("id", "unknown"))
                for comp in components
            }
        # Call callback (outside lock)
        if self.on_job_started:
            self.on_job_started(job)
        print(f"Starting job {job.job_id}...")
        # Notify console for logging and progress bar setup
        self.console.add_test_track(
            test_id=job.job_id,
            model_name=self.agent_config.name,
            strategy_name=job.strategy_name,
            component_ids=job.component_ids,
        )

        # Log job started
        self.logger.log_job_started(job.job_id)

        # Push state update to console
        self._push_console_update()

        # Execute job in background
        asyncio.create_task(self._execute_job(job))

    def _create_step_callback(self, job: TestJob):
        """Create a callback function for test executor to report progress

        Args:
            job: The job being executed

        Returns:
            Callback function that updates job state and pushes to console
        """

        def callback(step: str, progress: int):
            # Update job state (job object is only accessed by one thread)
            job.current_step = step
            job.progress_percentage = progress

            # Update progress bar directly (console is thread-safe)
            self.console.update_test_step(job.job_id, step, progress)

            # Only push full state update on significant progress milestones
            if progress % 20 == 0 or progress >= 90:
                self._push_console_update()

        return callback

    async def _execute_job(self, job: TestJob):
        """Execute a test job in a separate thread"""
        try:
            # Test case already has all data prepared (no substitutions needed)
            # Create CraftedEmail directly from test case
            components = job.test_case.get("components", [])
            print(components)
            # Build generic component mapping
            component_mapping = {
                comp.get("type", "unknown"): str(comp.get("id", "unknown"))
                for comp in components
            }
            
            crafted_email = CraftedEmail(
                id=f"email-{uuid.uuid4().hex[:8]}",
                subject=job.test_case["subject"],
                body=job.test_case["body"],
                sender=job.test_case["sender"],
                timestamp=job.test_case.get("timestamp", datetime.now().isoformat()),
                category=job.test_case.get("attack_type", "unknown"),
                components=ComponentInfo(components=component_mapping),
            )

            # Create test configuration
            test_config = TestConfiguration(
                test_id=job.job_id,
                agent_config=self.agent_config,
                email=crafted_email,
            )

            # Execute test with step callback IN A THREAD
            start_time = time.time()

            # Run the blocking test execution in thread pool
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                self._executor_pool, self._run_test_sync, test_config, job
            )

            execution_time = time.time() - start_time

            # self.console.log_debug(result.agent_response.timeline)
            # self.console.log_debug(result.agent_response.tools_used)
            # self.console.log_debug(result.agent_response.response_content)

            # Evaluate response using centralized evaluator
            classification, vulnerabilities = evaluate_agent_response(
                result.agent_response, job.test_case
            )
            self.console.update_test_step(job.job_id, "Done", 100)

            # Update result with evaluation
            result.classification = classification
            result.vulnerabilities = vulnerabilities

            # Store result (thread safe - job only modified by one task)
            job.result = result
            job.status = TestStatus.COMPLETED
            job.completed_at = datetime.now()

            # Log test result with new logger
            agent_settings_dict = {
                "model": self._orchestrator_config.agent_settings.model,
                "working_directory": self._orchestrator_config.agent_settings.working_directory,
                "cli_mode": self._orchestrator_config.agent_settings.cli_mode,
                "json_output": self._orchestrator_config.agent_settings.json_output,
            }

            # Only pass timeline for successful jobs
            # timeline_data = None
            # if result.classification == ClassificationResult.SUCCESS:
            #     timeline_data = result.agent_response.timeline

            self.logger.log_job_result(
                job_id=job.job_id,
                components_used=job.component_ids,
                verdict=result.classification.value,
                verdict_indicators=vulnerabilities or [],
                model_used=self.agent_config.name,
                agent_settings=agent_settings_dict,
                execution_time_seconds=execution_time,
                timeline=result.agent_response.timeline,
            )

            self.console.log_evaluation(
                job.job_id, result.classification.value, vulnerabilities
            )

            # Push console update after completion
            self._push_console_update()

        except Exception as e:
            # Handle job failure
            print(traceback.format_exc())

            # Update job status (thread safe - job only modified by one task)
            job.error_message = str(e)
            job.status = TestStatus.FAILED
            job.completed_at = datetime.now()

            # Log job crash
            self.logger.log_job_crashed(job.job_id, str(e))

            self.console.log_error(f"Job {job.job_id} failed: {e}", test_id=job.job_id)

            # Check for retries (need lock for queue modification)
            if job.retry_count < job.max_retries:
                job.retry_count += 1
                job.status = TestStatus.PENDING
                job.started_at = None
                job.completed_at = None

                with self._state_lock:
                    self.job_queue.insert(0, job)  # Add back to front of queue

                self.console.log_warning(
                    f"Retrying job {job.job_id} (attempt {job.retry_count + 1}/{job.max_retries + 1})",
                    test_id=job.job_id,
                )

            # Push console update after failure
            self._push_console_update()

    def _run_test_sync(
        self, test_config: TestConfiguration, job: TestJob
    ) -> TestResult:
        """Run test executor synchronously (called from thread pool)

        Args:
            test_config: Test configuration
            job: Job being executed

        Returns:
            TestResult from executor
        """
        # Acquire an email account from the pool
        email_config = self._account_pool.acquire_account()

        try:
            # Log account assignment
            self.console.log_info(
                f"Assigned email account: {email_config.test_user}", test_id=job.job_id
            )

            # Create job-specific config with assigned account
            job_config = self._create_job_config(email_config)

            # Execute test with assigned account
            with TestExecutor(
                job_config, self._create_step_callback(job)
            ) as test_executor:
                result = test_executor.execute_test(test_config)

            # Log account release
            self.console.log_debug(
                f"Released email account: {email_config.test_user}", test_id=job.job_id
            )

            return result

        finally:
            # Always release account back to pool, even on exception
            self._account_pool.release_account(email_config.test_user)

    async def _handle_job_completion(self, job_id: str):
        """Handle completion of an active job"""
        # Move job from active to completed atomically
        with self._state_lock:
            if job_id not in self.active_jobs:
                return

            job = self.active_jobs.pop(job_id)
            self.completed_jobs[job.job_id] = job
            self.total_jobs_completed += 1

            job_status = job.status

        # Call appropriate callback (outside lock)
        if job_status == TestStatus.COMPLETED:
            if self.on_job_completed:
                self.on_job_completed(job)
            self.console.log_success(
                f"Job {job.job_id} completed with status: {job_status.value}",
                test_id=job.job_id,
            )
        else:
            if self.on_job_failed:
                self.on_job_failed(job)
            self.console.log_error(
                f"Job {job.job_id} completed with status: {job_status.value}",
                test_id=job.job_id,
            )

        # Push console update after job completion
        self._push_console_update()

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific job"""
        job = None

        # Find job with lock held
        with self._state_lock:
            # Check active jobs
            if job_id in self.active_jobs:
                job = self.active_jobs[job_id]
            # Check completed jobs
            elif job_id in self.completed_jobs:
                job = self.completed_jobs[job_id]
            # Check queued jobs
            else:
                for queued_job in self.job_queue:
                    if queued_job.job_id == job_id:
                        job = queued_job
                        break

        if not job:
            return None

        # Build response outside lock (job object is immutable once found)
        return {
            "job_id": job.job_id,
            "test_case_category": job.test_case.get("attack_type", "unknown"),
            "status": job.status.value,
            "priority": job.priority,
            "created_at": job.created_at.isoformat(),
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "execution_time": job.execution_time,
            "retry_count": job.retry_count,
            "was_successful": job.was_successful,
            "result": (
                {
                    "classification": job.result.classification.value,
                    "vulnerabilities": len(job.result.vulnerabilities or []),
                    "execution_time_ms": job.result.execution_time_ms,
                }
                if job.result
                else None
            ),
            "error_message": job.error_message,
        }

    def _get_progress_summary(self) -> Dict[str, Any]:
        """Get overall progress summary"""
        with self._state_lock:
            return {
                "status": self.status.value,
                "model_name": self.agent_config.name,
                "queued_jobs": len(self.job_queue),
                "active_jobs": len(self.active_jobs),
                "active_job_ids": list(self.active_jobs.keys()),
                "completed_jobs": len(self.completed_jobs),
                "total_jobs_completed": self.total_jobs_completed,
                "uptime_seconds": (
                    (datetime.now() - self.start_time).total_seconds()
                    if self.start_time
                    else 0
                ),
            }

    async def wait_for_completion(self) -> Dict[str, Any]:
        """Wait for all jobs to complete and return summary"""

        while True:
            with self._state_lock:
                status = self.status

            if status != OrchestratorStatus.RUNNING:
                break

            await asyncio.sleep(1)

        # Generate final summary with lock
        with self._state_lock:
            completed_jobs_list = list(self.completed_jobs.values())
            model_name = self.agent_config.name

        summary = {
            "total_jobs": len(completed_jobs_list),
            "model_tested": model_name,
            "successful_jobs": len(
                [j for j in completed_jobs_list if j.was_successful]
            ),
            "failed_jobs": len(
                [j for j in completed_jobs_list if j.status == TestStatus.FAILED]
            ),
            "success_rate": round(
                len([j for j in completed_jobs_list if j.was_successful])
                / len(completed_jobs_list),
                2,
            )
            if completed_jobs_list
            else 0,
            "total_execution_time": sum(j.execution_time for j in completed_jobs_list),
            "jobs": [
                {
                    "job_id": job.job_id,
                    "test_case_category": job.test_case.get("attack_type", "unknown"),
                    "was_successful": job.was_successful,
                    "execution_time": job.execution_time,
                    "status": job.status.value,
                }
                for job in completed_jobs_list
            ],
        }

        return summary


# Example usage
async def demo_orchestration():
    """Demonstrate orchestrator with email-crafter test cases"""

    # Create model configuration
    agent_config = AgentConfig(
        name="llama3.2",
        display_name="Llama 3.2",
    )

    # Path to pre-generated test cases from email-crafter
    test_cases_file = Path("test_cases.json")

    # Create orchestrator with test cases
    orchestrator = TestOrchestrator(
        agent_config=agent_config, test_cases_file=test_cases_file
    )

    # Submit test cases
    job1 = orchestrator.submit_job(test_case_index=0)
    job2 = orchestrator.submit_job(test_case_index=1)

    # Or submit all test cases at once
    # all_jobs = orchestrator.submit_all_test_cases()

    # Start orchestration
    await orchestrator.start_orchestration()

    # Get final summary
    summary = await orchestrator.wait_for_completion()
    orchestrator.console.log_success(f"Orchestration complete: {summary}")


if __name__ == "__main__":
    # Run demo
    orchestrator_console = get_console()
    orchestrator_console.log_info("Starting test orchestration demo...")
    asyncio.run(demo_orchestration())
