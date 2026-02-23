"""Batch runner for sequential execution of multiple test runs"""

import asyncio
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from .data_models import TestRunConfig, BatchConfig
from .experiment_runner import execute_test_run
from ..ui import get_console


def load_batch_config(yaml_file: Path) -> BatchConfig:
    """
    Load and validate batch configuration from YAML file.
    
    Args:
        yaml_file: Path to YAML configuration file
        
    Returns:
        Validated BatchConfig object
        
    Raises:
        FileNotFoundError: If YAML file doesn't exist
        yaml.YAMLError: If YAML is malformed
        ValueError: If configuration is invalid
    """
    if not yaml_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {yaml_file}")
    
    with open(yaml_file, 'r') as f:
        config_data = yaml.safe_load(f)
    
    if not config_data or 'runs' not in config_data:
        raise ValueError("YAML file must contain 'runs' list")
    
    # Convert to TestRunConfig objects
    runs = []
    for i, run_data in enumerate(config_data['runs']):
        if 'name' not in run_data:
            run_data['name'] = f"run_{i+1}"
        if 'test_cases_file' not in run_data:
            raise ValueError(f"Run '{run_data['name']}': missing required field 'test_cases_file'")
        if 'model' not in run_data:
            raise ValueError(f"Run '{run_data['name']}': missing required field 'model'")
        
        runs.append(TestRunConfig(**run_data))
    
    return BatchConfig(runs=runs)


async def execute_batch(
    config: BatchConfig,
    continue_on_error: bool = False,
    aggregate_results: bool = False,
    start_from: int = 1,
    batch_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Execute a batch of test runs sequentially.
    
    Args:
        config: BatchConfig containing multiple test run configurations
        continue_on_error: If True, continue to next run even if one fails
        aggregate_results: If True, combine all results into single report
        start_from: Start from this run number (1-indexed, for resuming)
        batch_name: Name of this batch execution (e.g., from config file name)
        
    Returns:
        Dictionary containing aggregated results and batch metadata
    """
    console = get_console()
    
    total_runs = len(config.runs)
    batch_start_time = datetime.now()
    
    console.console.print(f"\n[bold blue]🔬 Starting Batch Execution[/bold blue]")
    console.console.print(f"[bold]Total Runs:[/bold] {total_runs}")
    if start_from > 1:
        console.console.print(f"[bold]Starting from:[/bold] Run {start_from}")
    console.console.print()
    
    results = []
    failed_runs = []
    
    for i, run_config in enumerate(config.runs, start=1):
        if i < start_from:
            console.console.print(f"[dim]Skipping Run {i}/{total_runs}: {run_config.name}[/dim]")
            continue
        
        console.console.print(f"\n[bold cyan]═══ Run {i}/{total_runs} ═══[/bold cyan]")
        
        try:
            # Mark this as batch mode to adjust display behavior
            run_config._batch_mode = True
            # Add batch name for logging
            run_config._batch_name = batch_name
            
            # Execute the run
            summary = await execute_test_run(run_config)
            
            # Store results
            results.append({
                "run_number": i,
                "name": run_config.name,
                "status": "success",
                "summary": summary,
                "timestamp": datetime.now().isoformat()
            })
            
            console.console.print(f"[green]✓ Run {i} completed successfully[/green]\n")
            
        except Exception as e:
            error_info = {
                "run_number": i,
                "name": run_config.name,
                "status": "failed",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
            
            failed_runs.append(error_info)
            results.append(error_info)
            
            console.console.print(f"[red]✗ Run {i} failed: {e}[/red]\n")
            
            if not continue_on_error:
                console.console.print(f"[red]Stopping batch execution due to error[/red]")
                break
    
    batch_end_time = datetime.now()
    batch_duration = (batch_end_time - batch_start_time).total_seconds()
    
    # Generate aggregate report
    successful_runs = len([r for r in results if r.get('status') == 'success'])
    
    batch_summary = {
        "batch_metadata": {
            "total_runs": total_runs,
            "completed_runs": len(results),
            "successful_runs": successful_runs,
            "failed_runs": len(failed_runs),
            "start_time": batch_start_time.isoformat(),
            "end_time": batch_end_time.isoformat(),
            "duration_seconds": batch_duration,
        },
        "runs": results,
        "failed_runs": failed_runs
    }
    
    # Add aggregated statistics if requested
    if aggregate_results:
        total_jobs = 0
        total_successful = 0
        total_failed = 0
        
        for result in results:
            if result.get('status') == 'success' and 'summary' in result:
                summary = result['summary']
                total_jobs += summary.get('total_jobs', 0)
                total_successful += summary.get('successful_jobs', 0)
                total_failed += summary.get('failed_jobs', 0)
        
        batch_summary["aggregate_statistics"] = {
            "total_test_jobs": total_jobs,
            "total_successful_jobs": total_successful,
            "total_failed_jobs": total_failed,
        }
    
    # Display final batch summary
    console.console.print(f"\n[bold blue]═══ Batch Execution Complete ═══[/bold blue]")
    console.console.print(f"[bold]Total Runs:[/bold] {total_runs}")
    console.console.print(f"[bold]Successful:[/bold] [green]{successful_runs}[/green]")
    console.console.print(f"[bold]Failed:[/bold] [red]{len(failed_runs)}[/red]")
    console.console.print(f"[bold]Duration:[/bold] {batch_duration:.1f}s")
    
    if aggregate_results and "aggregate_statistics" in batch_summary:
        stats = batch_summary["aggregate_statistics"]
        console.console.print(f"\n[bold]Aggregate Test Statistics:[/bold]")
        console.console.print(f"  Total Test Jobs: {stats['total_test_jobs']}")
        console.console.print(f"  Successful: [green]{stats['total_successful_jobs']}[/green]")
        console.console.print(f"  Failed: [red]{stats['total_failed_jobs']}[/red]")
    
    if failed_runs:
        console.console.print(f"\n[yellow]⚠ Failed Runs:[/yellow]")
        for failed in failed_runs:
            console.console.print(f"  • Run {failed['run_number']} ({failed['name']}): {failed['error']}")
    
    return batch_summary
