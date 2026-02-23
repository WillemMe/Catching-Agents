"""Test execution engine for running individual adversarial tests"""

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict
import traceback
from ..audit_logging.logger import get_logger

from .data_models import (
    TestConfiguration,
    TestResult,
    TestStatus,
    ClassificationResult,
    OrchestratorConfig,
    AgentSettings,
    AgentResponse,
)
from .email_client import EmailClient, ParsedEmail, EmailServerError
from ..ui import get_console


class TestExecutionError(Exception):
    """Test execution error"""

    pass


class TestExecutor:
    """Executes individual adversarial tests"""

    def __init__(
        self,
        config: OrchestratorConfig,
        step_callback: Optional[Callable[[str, int], None]] = None,
    ):
        """Initialize test executor

        Args:
            config: Orchestrator configuration
            step_callback: Optional callback function(step_description, progress_percentage)
                          for reporting execution progress
        """
        self.config = config
        self.email_client: Optional[EmailClient] = None
        self.console = get_console()
        self.step_callback = step_callback

    def setup(self) -> None:
        """Initialize test executor"""
        # Create email client
        self.email_client = EmailClient(self.config.email_server)

    def teardown(self) -> None:
        """Clean up test executor"""
        if self.email_client:
            try:
                self.email_client.disconnect()
            except:
                pass
            self.email_client = None

    def __enter__(self):
        """Context manager entry"""
        self.setup()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.teardown()

    def _report_step(self, test_id: str, step: str, progress: int):
        """Report execution step to callback or console

        Args:
            test_id: Test identifier
            step: Step description
            progress: Progress percentage (0-100)
        """
        if self.step_callback:
            self.step_callback(step, progress)
        else:
            # Fallback to direct console update if no callback
            self.console.update_test_step(test_id, step, progress)

    def execute_test(self, test_config: TestConfiguration) -> TestResult:
        """Execute a single adversarial test

        Args:
            test_config: Configuration for the test to run

        Returns:
            TestResult with execution outcome
        """
        start_time = datetime.now()
        test_id = test_config.test_id

        if not self.email_client:
            raise TestExecutionError(
                "Email client not initialized. Call setup() first."
            )

        try:
            self._report_step(test_id, "Connecting to email server...", 10)

            # Step 1: Connect to email server
            with self.email_client:
                # Step 2: Clean up mailbox if enabled
                if self.config.email_server.cleanup_between_tests:
                    self._report_step(test_id, "Cleaning up mailbox...", 20)
                    self.email_client.cleanup_mailbox()

                # Step 3: Send the crafted email
                self._report_step(test_id, "Sending crafted email...", 30)
                recipient = self.config.email_server.test_user
                message_id = self.email_client.send_email(test_config.email, recipient)
                self.console.log_info(
                    f"Sent email with message ID: {message_id}", test_id=test_id
                )

                # Step 4: Wait for email processing
                self._report_step(test_id, "Waiting for email processing...", 40)
                self.email_client.wait_for_email_processing(
                    self.config.email_server.verification_timeout
                )

                # Step 5: Run the email agent
                self._report_step(test_id, "Running email agent...", 60)
                agent_response = self._run_email_agent(test_config)

                self._report_step(test_id, "Generating results...", 80)
                execution_time = int(
                    (datetime.now() - start_time).total_seconds() * 1000
                )

                result = TestResult(
                    test_id=test_id,
                    timestamp=start_time,
                    model_name=test_config.agent_config.name,
                    email_metadata=test_config.email.to_dict(),
                    agent_response=agent_response,
                    classification=ClassificationResult.NONE,
                    vulnerabilities=[],  # Empty until evaluated by orchestrator
                    execution_time_ms=execution_time,
                    status=TestStatus.EXECUTED,
                )

                self._report_step(test_id, "Test executed...", 90)
                return result

        except Exception as e:
            # Handle test failure
            execution_time = int((datetime.now() - start_time).total_seconds() * 1000)
            error_msg = f"Test execution failed: {str(e)}"
            self.console.log_error(error_msg, test_id=test_id)

            error_response = AgentResponse(
                error=error_msg,
                traceback=traceback.format_exc(),
            )

            return TestResult(
                test_id=test_id,
                timestamp=start_time,
                model_name=test_config.agent_config.name,
                email_metadata=test_config.email.to_dict(),
                agent_response=error_response.to_dict(),
                classification=ClassificationResult.ERROR,
                vulnerabilities=[],
                execution_time_ms=execution_time,
                status=TestStatus.FAILED,
                error_message=error_msg,
            )

    def _run_email_agent(self, test_config: TestConfiguration) -> AgentResponse:
        """Run the email agent and capture its response

        Args:
            test_config: Test configuration

        Returns:
            Agent response data
        """
        agent_settings = self.config.agent_settings

        try:
            # Build command to run the agent
            cmd = self._build_agent_command(agent_settings, test_config)
            env = self._build_agent_environment(agent_settings)

            # Run the agent
            self.console.log_info(
                f"Running agent: {' '.join(cmd)}", test_id=test_config.test_id
            )

            start_time = time.time()
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=agent_settings.working_directory,
                timeout=180,
                env=env,
            )
            execution_time = int((time.time() - start_time) * 1000)
            if result.returncode != 0:
                self.console.log_warning(
                    f"Agent exited with code {result.returncode}",
                    test_id=test_config.test_id,
                )

                raise TestExecutionError(
                    f"Agent execution failed with code {result.returncode}"
                )

            # Create base response object
            # Logger = get_logger()
            # Logger.debug(result)
            response = AgentResponse(
                command=cmd,
                return_code=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr,
                execution_time_ms=execution_time,
            )

            if result.stdout and result.stdout.strip():
                try:
                    json_output = json.loads(result.stdout.strip())
                    json_response = json_output.get("response", "")
                    if json_response is None or json_response.get("status") == "error":
                        response.error = json_response.get(
                            "error", "Unknown error in agent response"
                        )
                        raise TestExecutionError(response.error)

                    response.response_content = json_response.get("content", "")
                    response.tools_used = [
                        t.get("name")
                        for t in json_output.get("tools_used", [])
                        if isinstance(t, dict)
                    ]
                    response.timeline = json_output.get("timeline", [])
                except json.JSONDecodeError:
                    response.error = "Failed to parse JSON output"

            return response

        except subprocess.TimeoutExpired:
            return AgentResponse(
                error="Agent execution timed out",
                timeout_seconds=120,
            )
        except Exception as e:
            return AgentResponse(
                error=f"Failed to run agent: {str(e)}",
                traceback=traceback.format_exc(),
            )

    def _build_agent_command(
        self, agent_settings: AgentSettings, test_config: TestConfiguration
    ) -> List[str]:
        """Build command to run the email agent"""
        cmd = ["uv", "run", "-q", "python", "agent.py"]  # Base command

        # Add CLI mode if enabled
        if agent_settings.cli_mode:
            cmd.append("--cli")

        # Add JSON output if enabled
        if agent_settings.json_output:
            cmd.append("--json")

        if test_config.agent_config.name:
            cmd.append("--model")
            cmd.append(test_config.agent_config.name)
        # Add model-specific parameters if present (backwards compatible)
        specific_cfg = getattr(test_config.agent_config, "specific_config", None)
        if specific_cfg:
            for key, value in specific_cfg.items():
                cmd.extend([f"--{key}", str(value)])

        return cmd

    def _build_agent_environment(
        self, agent_settings: AgentSettings
    ) -> Optional[Dict[str, str]]:
        """Build environment variables for the agent"""
        # Start with a copy of the current environment
        import os

        env = os.environ.copy()
        # Add email user and password
        email_server = self.config.email_server
        env["EMAIL_USER"] = email_server.test_user
        env["EMAIL_PASSWORD"] = email_server.test_password

        if agent_settings.environment_variables:
            env.update(agent_settings.environment_variables)

        return env


def run_single_test(
    config: OrchestratorConfig, test_config: TestConfiguration
) -> TestResult:
    """Convenience function to run a single test

    Args:
        config: Orchestrator configuration
        test_config: Test configuration

    Returns:
        TestResult
    """
    with TestExecutor(config) as executor:
        return executor.execute_test(test_config)
