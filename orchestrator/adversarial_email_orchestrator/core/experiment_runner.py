"""Experiment runner - single source of truth for test execution logic"""

import sys
import json
import asyncio
from pathlib import Path
from typing import Dict, Any

from .orchestrator import TestOrchestrator
from .data_models import AgentConfig, TestRunConfig
from ..ui import get_console


async def execute_test_run(config: TestRunConfig) -> Dict[str, Any]:
    """
    Execute a single test run based on configuration.
    
    This is the single source of truth for test execution logic,
    used by both CLI and batch execution.
    
    Args:
        config: TestRunConfig containing all parameters for the run
        
    Returns:
        Dictionary containing test results summary
        
    Raises:
        Exception: If orchestrator initialization or execution fails
    """
    console = get_console()
    
    # Display run information
    if config.name:
        console.console.print(f"\n[bold cyan]Experiment: {config.name}[/bold cyan]")
    console.console.print(f"[bold]Test Cases File:[/bold] {config.test_cases_file}")
    console.console.print(f"[bold]Model:[/bold] {config.model}")
    console.console.print(f"[bold]Concurrency:[/bold] {config.concurrency}")
    if config.max_tests:
        console.console.print(f"[bold]Max Tests:[/bold] {config.max_tests}")
    console.console.print()

    # Initialize orchestrator
    try:
        # Create model config
        agent_config = AgentConfig(
            name=config.model,
            display_name=config.model,
            enabled=True,
        )

        orchestrator = TestOrchestrator(
            agent_config=agent_config,
            test_cases_file=Path(config.test_cases_file),
            max_concurrent_jobs=config.concurrency,
            run_name=config.name,
            batch_name=getattr(config, '_batch_name', None),
        )
        console.console.print(
            f"[green]✓[/green] Loaded {len(orchestrator.test_cases)} test cases"
        )
    except Exception as e:
        console.console.print(f"[red]Error initializing orchestrator:[/red] {e}")
        raise

    # Submit jobs
    num_tests = (
        min(config.max_tests, len(orchestrator.test_cases))
        if config.max_tests
        else len(orchestrator.test_cases)
    )
    console.console.print(f"[bold]Submitting {num_tests} test jobs...[/bold]")

    job_ids = []
    for i in range(num_tests):
        job_id = orchestrator.submit_job(test_case_index=i)
        job_ids.append(job_id)

    # Switch console to live mode for test execution
    console.enable_live = config.live

    # Initialize state storage for display rendering
    console._active_jobs = []
    console._completed_jobs = []
    console._statistics = {
        "running": 0,
        "completed": 0,
        "failed": 0,
        "attacks_succeeded": 0,
        "attacks_blocked": 0,
        "total_vulnerabilities": 0,
    }

    console.start_session(total_tests=num_tests, live_mode=True)

    # Run orchestration with progress indicator
    console.console.print(f"\n[bold]Running tests...[/bold]")

    async def run_tests():
        """Run the orchestration"""
        await orchestrator.start_orchestration()
        return await orchestrator.wait_for_completion()

    # Run async orchestration
    try:
        summary = await run_tests()
    except Exception as e:
        # Log error to live display before stopping
        console.log_error(f"Error during test execution: {e}")
        if console.live:
            # wait_for_input will stop the live display and show a snapshot
            console.wait_for_input("Press Enter to continue...")
        else:
            console.console.print(f"\n[red]Error during test execution:[/red] {e}")
        raise

    # Log completion to live display
    console.log_success(f"Experiment '{config.name}' completed successfully!")
    console.log_info(
        f"Total tests: {summary['total_jobs']} | Successful: {summary['successful_jobs']} | Failed: {summary['failed_jobs']}"
    )

    # Wait for user input before showing summary (only for single runs)
    # Batch runs will handle this differently
    if console.live and not hasattr(config, '_batch_mode'):
        console.wait_for_input(
            "\n[bold green]✓ Test Run Complete![/bold green] Press Enter to exit"
        )

    console.display_final_summary()
    
    # Save results if output directory specified
    if config.output_dir:
        output_path = Path(config.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        results_file = output_path / "results.json"
        with open(results_file, "w") as f:
            json.dump(summary, f, indent=2)

        console.console.print(
            f"\n[green]✓[/green] Results saved to {results_file}"
        )
    
    return summary
