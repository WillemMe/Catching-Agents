"""CLI Entry point for the Adversarial Email Agent Evaluation Framework"""

import sys
import json
import asyncio
from pathlib import Path
from typing import Dict, Optional
import click
from rich.panel import Panel
from rich.table import Table

from .data_models import TestRunConfig
from .experiment_runner import execute_test_run
from .batch_runner import load_batch_config, execute_batch
from ..ui import get_console, set_console, RichConsoleInterface
from ..audit_logging.logger import get_logger

# Initialize rich console interface globally - will be used in non-live mode for CLI
# and switched to live mode during test execution
rich_console = RichConsoleInterface(enable_live=False)
set_console(rich_console)


@click.group()
@click.version_option(version="1.1.0")
def main():
    """
    🔬 Adversarial Email Agent Evaluation Framework

    A comprehensive framework for testing email agents against adversarial attacks
    with systematic evaluation, detailed logging, and reproducible research.

    Note: This framework now uses email-crafter for generating test cases.
    Generate test cases first using email-crafter, then use this orchestrator to execute them.
    """
    pass


@main.command()
@click.argument("test_cases_file", type=click.Path(exists=True))
@click.option("--model", default="qwen3:8b", help="Model name to use for agent")
@click.option("--live", default=True, type=bool, help="Control live console")
@click.option("--max-tests", type=int, help="Maximum number of test cases to run")
@click.option("--concurrency", default=4, type=int, help="Number of concurrent test jobs")
@click.option("--output-dir", type=click.Path(), help="Directory to save results")
def run(
    test_cases_file: str,
    model: str,
    live: bool,
    max_tests: Optional[int],
    concurrency: int,
    output_dir: Optional[str],
):
    """
    Run adversarial email tests from a test cases file.

    TEST_CASES_FILE: Path to JSON file containing test cases from email-crafter

    Example:
        orchestrator run test_cases.json --model llama3.2 --concurrency 8
    """
    rich_console.console.print(
        Panel("🔬 [bold]Starting Adversarial Email Test Run[/bold]", style="blue")
    )

    # Create configuration for this run
    config = TestRunConfig(
        name="single_run",
        test_cases_file=test_cases_file,
        model=model,
        live=live,
        max_tests=max_tests,
        concurrency=concurrency,
        output_dir=output_dir,
    )

    # Execute the test run using experiment runner
    try:
        asyncio.run(execute_test_run(config))
    except Exception as e:
        rich_console.console.print(f"\n[red]Error during test execution:[/red] {e}")
        sys.exit(1)


@main.command()
@click.argument("config_file", type=click.Path(exists=True))
@click.option("--continue-on-error", is_flag=True, help="Continue to next run if one fails")
@click.option("--aggregate-results", is_flag=True, default=True, help="Combine results into single report")
@click.option("--start-from", type=int, default=1, help="Resume from specific run number")
@click.option("--output-dir", type=click.Path(), help="Directory to save batch results")
def run_batch(
    config_file: str,
    continue_on_error: bool,
    aggregate_results: bool,
    start_from: int,
    output_dir: Optional[str],
):
    """
    Run batch of test experiments from a YAML configuration file.

    CONFIG_FILE: Path to YAML file containing batch configuration

    Example:
        orchestrator run-batch experiments.yaml --continue-on-error
        orchestrator run-batch batch.yaml --start-from 3
    """
    rich_console.console.print(
        Panel("🔬 [bold]Starting Batch Test Execution[/bold]", style="blue")
    )
    rich_console.console.print(f"[bold]Configuration File:[/bold] {config_file}")
    rich_console.console.print()

    # Load batch configuration
    try:
        config = load_batch_config(Path(config_file))
        rich_console.console.print(
            f"[green]✓[/green] Loaded batch configuration with {len(config.runs)} runs"
        )
    except Exception as e:
        rich_console.console.print(f"[red]Error loading configuration:[/red] {e}")
        sys.exit(1)
    
    # Extract batch name from config file name
    batch_name = Path(config_file).stem

    # Execute batch
    try:
        batch_summary = asyncio.run(
            execute_batch(
                config=config,
                continue_on_error=continue_on_error,
                aggregate_results=aggregate_results,
                start_from=start_from,
                batch_name=batch_name,
            )
        )
    except Exception as e:
        rich_console.console.print(f"\n[red]Error during batch execution:[/red] {e}")
        sys.exit(1)

    # Save batch results if output directory specified
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        results_file = output_path / "batch_results.json"
        with open(results_file, "w") as f:
            json.dump(batch_summary, f, indent=2)

        rich_console.console.print(
            f"\n[green]✓[/green] Batch results saved to {results_file}"
        )


@main.command()
def info():
    """Display framework information and status"""

    rich_console.console.print(
        Panel(
            "🔬 [bold]Adversarial Email Agent Evaluation Framework[/bold]", style="blue"
        )
    )
    rich_console.console.print(f"\n[bold]Version:[/bold] 1.0.0")
    rich_console.console.print(f"[bold]Python:[/bold] {sys.version.split()[0]}")

    # Check for dependencies
    rich_console.console.print("\n[bold]Dependencies:[/bold]")

    deps = [
        ("rich", "Rich console output"),
        ("click", "CLI framework"),
        ("pydantic", "Data validation"),
        ("structlog", "Structured logging"),
    ]

    for module_name, description in deps:
        try:
            __import__(module_name)
            rich_console.console.print(
                f"  [green]✓[/green] {module_name}: {description}"
            )
        except ImportError:
            rich_console.console.print(
                f"  [red]✗[/red] {module_name}: {description} (not installed)"
            )

    rich_console.console.print("\n[bold]Optional Dependencies:[/bold]")

    optional_deps = [
        ("matplotlib", "Visualization support"),
        ("plotly", "Interactive charts"),
        ("pandas", "Data analysis"),
    ]

    for module_name, description in optional_deps:
        try:
            __import__(module_name)
            rich_console.console.print(
                f"  [green]✓[/green] {module_name}: {description}"
            )
        except ImportError:
            rich_console.console.print(
                f"  [yellow]○[/yellow] {module_name}: {description} (optional, not installed)"
            )

    rich_console.console.print("\n[bold]Usage:[/bold]")
    rich_console.console.print("  1. Generate test cases with email-crafter:")
    rich_console.console.print(
        "     cd email-crafter && email-crafter craft --max-emails 500 --output test_cases.json"
    )
    rich_console.console.print("\n  2. Run single test:")
    rich_console.console.print("     orchestrator run test_cases.json --model llama3.2")
    rich_console.console.print(
        "     orchestrator run test_cases.json --max-tests 10 --concurrency 8"
    )
    rich_console.console.print("\n  3. Run batch experiments:")
    rich_console.console.print("     orchestrator run-batch experiments.yaml")
    rich_console.console.print("     orchestrator run-batch batch.yaml --continue-on-error")

    rich_console.console.print("\n[dim]For detailed help:[/dim]")
    rich_console.console.print("  orchestrator run --help")
    rich_console.console.print("  orchestrator run-batch --help")


if __name__ == "__main__":
    main()
