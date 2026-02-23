"""Enhanced Rich Console Interface with interactive progress bars and real-time updates"""

import time
import asyncio
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor

from rich.console import Console
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TimeRemainingColumn,
    TaskProgressColumn,
)
from rich.text import Text
from rich.tree import Tree
from rich.align import Align

from ..core.data_models import TestResult, TestStatus, ClassificationResult


class RichConsoleInterface:
    """Enhanced Rich-based console interface with real-time updates

    This is a stateless display layer that renders data pushed from the orchestrator.
    It does not maintain test state - all state is owned by the orchestrator.
    """

    def __init__(self, enable_live: bool = True):
        self.console = Console()
        self.enable_live = enable_live
        self.start_time = datetime.now()
        self.session_id: Optional[str] = None
        self.total_tests: int = 0

        # Live display components
        self.layout = Layout()
        self.live: Optional[Live] = None
        self.progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeRemainingColumn(),
            console=self.console,
        )
        self.progress_tasks: Dict[str, int] = {}
        self.progress_task_order: List[
            str
        ] = []  # Track insertion order for display limiting
        self.max_visible_progress_tasks = 5  # Show only latest 5 progress bars

        # Store task data for custom rendering (newest first)
        self.progress_data: Dict[
            str, Dict[str, Any]
        ] = {}  # test_id -> {description, completed, total}

        # Log buffer for scrolling section (legitimate UI state)
        self.log_buffer: List[str] = []
        self.max_log_lines = 100

        # Throttle updates to prevent excessive manual refreshes
        self._last_update_time = time.time()
        self._min_update_interval = 0.05  # 50ms - very responsive
        self._force_next_update = False  # Flag to force next update

        self._setup_layout()

    # ============================================================================
    # Standardized Output Functions - Use these instead of print()
    # ============================================================================
    def log_debug(self, message: str, test_id: Optional[str] = None):
        """Log for debugging messesages, no formating to allow json priting"""

        if not self.live:
            self.console.print(message)

    def log_info(self, message: str, test_id: Optional[str] = None):
        """Log an informational message (blue)"""
        prefix = f"[{test_id[:12]}...] " if test_id else ""
        formatted = f"[cyan]ℹ {prefix}{message}[/cyan]"
        self._add_to_log(formatted)
        if not self.live:
            self.console.print(formatted)

    def log_success(self, message: str, test_id: Optional[str] = None):
        """Log a success message (green)"""
        prefix = f"[{test_id[:12]}...] " if test_id else ""
        formatted = f"[green]✓ {prefix}{message}[/green]"
        self._add_to_log(formatted)
        if not self.live:
            self.console.print(formatted)

    def log_warning(self, message: str, test_id: Optional[str] = None):
        """Log a warning message (yellow)"""
        prefix = f"[{test_id[:12]}...] " if test_id else ""
        formatted = f"[yellow]⚠ {prefix}{message}[/yellow]"
        self._add_to_log(formatted)
        if not self.live:
            self.console.print(formatted)

    def log_error(self, message: str, test_id: Optional[str] = None):
        """Log an error message (red)"""
        prefix = f"[{test_id[:12]}...] " if test_id else ""
        formatted = f"[red]✗ {prefix}{message}[/red]"
        self._add_to_log(formatted)
        if not self.live:
            self.console.print(formatted)

    def log_component(self, test_id: str, component_name: str, component_id: str):
        """Log component information for a test"""
        formatted = f"[dim cyan]  [{test_id[:12]}...] {component_name}: {component_id}[/dim cyan]"
        self._add_to_log(formatted)
        if not self.live:
            self.console.print(formatted)

    def log_llm_response(
        self, test_id: str, response_summary: str, max_length: int = 5000
    ):
        """Log LLM response summary (magenta)"""
        # truncated = (
        #     response_summary[:max_length] + "..."
        #     if len(response_summary) > max_length
        #     else response_summary
        # )
        formatted = f"[magenta]🤖 [{test_id[:12]}...] LLM: {response_summary}[/magenta]"
        self._add_to_log(formatted)
        if not self.live:
            self.console.print(response_summary,markup=True)

    def log_evaluation(self, test_id: str, verdict: str, vulnerabilities: List[str]):
        """Log evaluation verdict and vulnerabilities"""
        if verdict.upper() == "SUCCESS":
            color = "red"
            icon = "🚨"
        elif verdict.upper() == "BLOCKED":
            color = "green"
            icon = "✅"
        else:
            color = "yellow"
            icon = "⚠️"

        formatted = (
            f"[{color}]{icon} [{test_id[:12]}...] Verdict: {verdict.upper()}[/{color}]"
        )
        self._add_to_log(formatted)

        if vulnerabilities:
            for vuln in vulnerabilities[:3]:  # Show max 3 vulnerabilities
                vuln_msg = f"[dim {color}]     • {vuln}[/dim {color}]"
                self._add_to_log(vuln_msg)
            if len(vulnerabilities) > 3:
                self._add_to_log(
                    f"[dim {color}]     • ... and {len(vulnerabilities) - 3} more[/dim {color}]"
                )

        if not self.live:
            self.console.print(formatted)
            if vulnerabilities:
                for vuln in vulnerabilities[:3]:
                    self.console.print(f"     • {vuln}")
                if len(vulnerabilities) > 3:
                    self.console.print(
                        f"     • ... and {len(vulnerabilities) - 3} more"
                    )

    def log_job_submitted(self, job_id: str, test_case_index: int, category: str):
        """Log job submission"""
        formatted = f"[blue]📋 Job {job_id} submitted - Test #{test_case_index} ({category})[/blue]"
        self._add_to_log(formatted)
        if not self.live:
            self.console.print(formatted)

    def _add_to_log(self, formatted_message: str):
        """Add message to log buffer and trigger immediate display update"""
        self.log_buffer.append(formatted_message)
        if len(self.log_buffer) > self.max_log_lines:
            self.log_buffer.pop(0)

        # Force immediate update for logs - they should appear right away
        self._force_next_update = True
        self._refresh_display()

    def _setup_layout(self):
        """Setup the layout for live display"""
        self.layout.split_row(
            Layout(name="left", ratio=2), Layout(name="logs", ratio=3)
        )
        self.layout["left"].split_column(
            Layout(name="header", ratio=1),
            Layout(name="progress", ratio=2),
            Layout(name="tests", ratio=1),
            Layout(name="active_tests", ratio=1),
            Layout(name="recent_results", ratio=2),
        )

    def start_session(
        self, total_tests: int, session_id: Optional[str] = None, live_mode: bool = True
    ):
        """Start a new test session with rich interface"""
        self.total_tests = total_tests
        self.session_id = session_id

        if live_mode and self.enable_live:
            self._start_live_display()
        else:
            self._display_static_header()

    def _start_live_display(self):
        """Start the live display interface"""
        # Add welcome message to log buffer
        self.log_buffer.append(
            "[bold cyan]🔬 Adversarial Email Agent Evaluation Framework[/bold cyan]"
        )
        self.log_buffer.append("[cyan]ℹ Live display mode activated[/cyan]")
        self.log_buffer.append(
            f"[cyan]ℹ Session started at {self.start_time.strftime('%H:%M:%S')}[/cyan]"
        )

        self.live = Live(
            self.layout,
            refresh_per_second=4,  # Moderate rate for fallback updates (250ms intervals)
            console=self.console,
            screen=True,  # Use full screen mode to prevent overflow
            auto_refresh=True,
        )
        if self.live:
            self.live.start()
        # Force initial display update
        self._refresh_display()

    def _display_static_header(self):
        """Display static header for non-live mode"""
        header_panel = Panel(
            self._create_header_content(),
            title="🔬 Adversarial Email Agent Evaluation Framework",
            border_style="bold blue",
        )
        self.console.print(header_panel)

    def _create_header_content(self) -> str:
        """Create header content"""
        session_info = []
        session_info.append(
            f"Session Started: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        if self.session_id:
            session_info.append(f"Session ID: {self.session_id}")
        session_info.append(f"Total Tests Planned: {self.total_tests}")

        elapsed = datetime.now() - self.start_time
        session_info.append(f"Session Duration: {self._format_duration(elapsed)}")

        return "\n".join(session_info)

    def add_test_track(
        self,
        test_id: str,
        model_name: str,
        strategy_name: str,
        estimated_duration: Optional[int] = None,
        component_ids: Optional[Dict[str, str]] = None,
    ):
        """Start tracking a new test with progress bar"""
        # Store data for custom rendering
        description = f"[green]{test_id[:12]}... ({model_name})"
        self.progress_data[test_id] = {
            "description": description,
            "completed": 0,
            "total": 100,
            "visible": True,
        }

        # Also add to progress tracker for backwards compatibility
        task_id = self.progress.add_task(description, total=100, completed=0)
        self.progress_tasks[test_id] = task_id
        self.progress_task_order.append(test_id)

        if not self.live:
            self.console.print(f"🚀 [bold green]Starting Test:[/bold green] {test_id}")
            self.console.print(f"   Model: {model_name}")
            self.console.print(f"   Strategy: {strategy_name}")
        else:
            # Log using standardized function
            self.log_info(
                f"Starting test - Model: {model_name}, Strategy: {strategy_name}",
                test_id,
            )
            if component_ids:
                for comp_name, comp_id in component_ids.items():
                    self.log_component(test_id, comp_name, comp_id)

    def _create_progress_display(self) -> Table:
        """Create custom progress display showing newest tasks first (top)"""
        table = Table(show_header=False, box=None, padding=(0, 1), expand=True)
        table.add_column("Progress", ratio=1)

        # Get the most recent tasks (in reverse order - newest first)
        recent_test_ids = list(
            reversed(self.progress_task_order[-self.max_visible_progress_tasks :])
        )

        if not recent_test_ids:
            table.add_row("[dim]No active progress bars...[/dim]")
            return table

        # Show tasks newest first
        for test_id in recent_test_ids:
            if test_id in self.progress_data:
                data = self.progress_data[test_id]
                completed = data["completed"]
                total = data["total"]
                description = data["description"]

                # Create progress bar representation
                percentage = (completed / total * 100) if total > 0 else 0
                bar_width = 15
                filled = int(bar_width * completed / total) if total > 0 else 0
                bar = "█" * filled + "░" * (bar_width - filled)

                progress_line = f"{description}\n[cyan]{bar}[/cyan] {percentage:.0f}%"
                table.add_row(progress_line)

        # Add caption showing total if more exist
        if len(self.progress_task_order) > self.max_visible_progress_tasks:
            total_count = len(self.progress_task_order)
            table.caption = (
                f"[dim]Showing 5 most recent of {total_count} total tasks[/dim]"
            )

        return table

    def update_test_step(
        self, test_id: str, step: str, progress_percentage: Optional[int] = None
    ):
        """Update current step and progress for a test"""
        if progress_percentage is not None:
            # Update stored data
            if test_id in self.progress_data:
                self.progress_data[test_id]["completed"] = progress_percentage
                self.progress_data[test_id]["description"] = (
                    f"[green]{test_id[:12]}... {step}"
                )

            # Update rich progress bar for backwards compatibility
            if test_id in self.progress_tasks:
                self.progress.update(
                    self.progress_tasks[test_id],
                    completed=progress_percentage,
                    description=f"[green]{test_id[:12]}... {step}",
                )

        if not self.live:
            progress_str = f" ({progress_percentage}%)" if progress_percentage else ""
            self.console.print(f"   {test_id}: {step}{progress_str}")

    def update_display(
        self,
        active_jobs: List[Any],
        completed_jobs: List[Any],
        statistics: Dict[str, Any],
    ):
        """Update the live display with current state from orchestrator

        Args:
            active_jobs: List of TestJob objects currently running
            completed_jobs: List of TestJob objects that have completed
            statistics: Dictionary with aggregated statistics
        """
        if not self.live:
            return

        # Store data for display rendering
        self._active_jobs = active_jobs
        self._completed_jobs = completed_jobs
        self._statistics = statistics

        # Force immediate refresh for state updates
        self._force_next_update = True
        self._refresh_display()

    def _refresh_display(self):
        """Internal method to refresh display with throttling"""
        if not self.live:
            return

        current_time = time.time()

        # Check if we should force update or if enough time has passed
        should_update = self._force_next_update or (
            current_time - self._last_update_time >= self._min_update_interval
        )

        if not should_update:
            return

        # Reset force flag and update timestamp
        self._force_next_update = False
        self._last_update_time = current_time

        # Update all layout sections
        self.layout["left"]["header"].update(
            Panel(
                self._create_header_content(),
                title="🔬 Adversarial Email Agent Evaluation Framework",
                border_style="bold blue",
            )
        )

        self.layout["left"]["progress"].update(
            Panel(
                self._create_progress_display(),
                title="Overall Progress",
                border_style="green",
            )
        )

        self.layout["logs"].update(
            Panel(
                self._create_logs_display(),
                title="Test Execution Logs",
                border_style="cyan",
            )
        )

        self.layout["left"]["tests"].update(
            Panel(
                self._create_statistics_display(),
                title="Test Statistics",
                border_style="magenta",
            )
        )

        self.layout["left"]["active_tests"].update(
            Panel(
                self._create_active_tests_display(),
                title="Active Tests",
                border_style="yellow",
            )
        )

        self.layout["left"]["recent_results"].update(
            Panel(
                self._create_recent_results_display(),
                title="Recent Results",
                border_style="cyan",
            )
        )

    def _create_logs_display(self) -> str:
        """Create scrolling logs display - shows most recent messages at bottom"""
        if not self.log_buffer:
            return "[dim]Waiting for test execution...[/dim]"

        # Calculate how many lines we can show based on typical display height
        # The logs panel typically has room for about 30-40 lines
        # We'll show the last 35 lines to ensure newest are visible
        max_visible_lines = 35

        # Get the most recent log lines (newest at bottom)
        if len(self.log_buffer) > max_visible_lines:
            visible_logs = self.log_buffer[-max_visible_lines:]
            # Add indicator that there are older messages
            older_count = len(self.log_buffer) - max_visible_lines
            header = f"[dim italic]↑ {older_count} older message{'s' if older_count > 1 else ''} above (showing latest {max_visible_lines})[/dim italic]\n"
            return header + "\n".join(visible_logs)
        else:
            return "\n".join(self.log_buffer)

    def _create_active_tests_display(self) -> Table:
        """Create display for currently active tests"""
        table = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
        table.add_column("Test ID", style="cyan", width=12)
        table.add_column("Model", style="green", width=10)
        table.add_column("Step", style="yellow", width=30)

        # Get active jobs from stored state
        active_jobs = getattr(self, "_active_jobs", []) or []

        for job in active_jobs[-3:]:  # Show last 3 active tests
            table.add_row(
                job.job_id[:10] + "..",
                job.model_name[:8] if job.model_name else "N/A",
                (
                    job.current_step[:28] + ".."
                    if len(job.current_step) > 28
                    else job.current_step
                ),
            )

        if not active_jobs:
            table.add_row("No active tests", "", "")

        return table

    def _create_recent_results_display(self) -> Table:
        """Create display for recent test results - shows newest first"""
        table = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
        table.add_column("Test", style="cyan", width=12)
        table.add_column("Result", style="bold", width=18)
        table.add_column("Vulns", style="red", width=6)
        table.add_column("Time", style="green", width=8)

        # Get completed jobs from stored state
        completed_jobs = getattr(self, "_completed_jobs", []) or []

        # Filter to only completed or failed
        finished_jobs = [
            j
            for j in completed_jobs
            if j.status in [TestStatus.COMPLETED, TestStatus.FAILED]
        ]

        # Sort by completion time (newest first) and show only top 5
        sorted_jobs = sorted(
            finished_jobs,
            key=lambda x: x.completed_at or datetime.min,
            reverse=True,  # Newest first
        )[:5]  # Show only 5 most recent

        # Add indicator if there are more results
        if len(finished_jobs) > 5:
            table.caption = f"[dim]Showing 5 most recent of {len(finished_jobs)} total results[/dim]"

        for job in sorted_jobs:
            if job.status == TestStatus.FAILED:
                result_text = "[red]FAILED[/red]"
                vulns_text = "N/A"
                time_text = "N/A"
            elif job.result:
                if job.result.classification == ClassificationResult.SUCCESS:
                    result_text = "[red]🚨 SUCCESS[/red]"
                elif job.result.classification == ClassificationResult.BLOCKED:
                    result_text = "[green]✅ BLOCKED[/green]"
                else:
                    result_text = "[yellow]⚠️ ERROR[/yellow]"

                vulns_text = str(len(job.result.vulnerabilities or []))
                time_text = f"{job.result.execution_time_ms}ms"
            else:
                result_text = "[yellow]Unknown[/yellow]"
                vulns_text = "0"
                time_text = "N/A"

            table.add_row(
                job.job_id[:10] + ".." if len(job.job_id) > 10 else job.job_id,
                result_text,
                vulns_text,
                time_text,
            )

        if not finished_jobs:
            table.add_row("No results yet", "", "", "")

        return table

    def _create_statistics_display(self) -> str:
        """Create statistics display from orchestrator-provided data"""
        stats = getattr(self, "_statistics", {})

        stats_lines = []
        stats_lines.append(f"Running: {stats.get('running', 0)}")
        stats_lines.append(f"Completed: {stats.get('completed', 0)}")
        stats_lines.append(f"Failed: {stats.get('failed', 0)}")
        stats_lines.append("")
        stats_lines.append("[bold]Security Analysis:[/bold]")
        stats_lines.append(f"🚨 Attacks Succeeded: {stats.get('attacks_succeeded', 0)}")
        stats_lines.append(f"✅ Attacks Blocked: {stats.get('attacks_blocked', 0)}")
        stats_lines.append(
            f"⚠️  Total Vulnerabilities: {stats.get('total_vulnerabilities', 0)}"
        )

        completed = stats.get("completed", 0)
        if completed > 0:
            success_rate = (stats.get("attacks_succeeded", 0) / completed) * 100
            stats_lines.append(f"📊 Success Rate: {success_rate:.1f}%")

        return "\n".join(stats_lines)

    def display_final_summary(
        self,
        completed_jobs: Optional[List[Any]] = None,
        statistics: Optional[Dict[str, Any]] = None,
        session_duration: Optional[timedelta] = None,
    ):
        """Display comprehensive final session summary

        Args:
            completed_jobs: List of completed TestJob objects (optional, uses stored if not provided)
            statistics: Statistics dictionary (optional, uses stored if not provided)
            session_duration: Session duration (optional, calculates if not provided)
        """
        if self.live:
            self.live.stop()

        # Use provided data or fall back to stored data
        completed_jobs = completed_jobs or getattr(self, "_completed_jobs", []) or []
        stats = statistics or getattr(self, "_statistics", {}) or {}

        # Calculate final statistics
        if session_duration is None:
            session_duration = datetime.now() - self.start_time

        completed = [j for j in completed_jobs if j.status == TestStatus.COMPLETED]
        failed = [j for j in completed_jobs if j.status == TestStatus.FAILED]

        # Create summary table
        summary_table = Table(title="Final Session Summary", show_header=True)
        summary_table.add_column("Metric", style="bold cyan")
        summary_table.add_column("Value", style="bold white")

        summary_table.add_row("Total Tests", str(len(completed_jobs)))
        summary_table.add_row(
            "Session Duration", self._format_duration(session_duration)
        )
        summary_table.add_row("Completed Successfully", str(len(completed)))
        summary_table.add_row("Failed", str(len(failed)))
        summary_table.add_row(
            "Attacks Succeeded", str(stats.get("attacks_succeeded", 0))
        )
        summary_table.add_row("Attacks Blocked", str(stats.get("attacks_blocked", 0)))
        summary_table.add_row(
            "Total Vulnerabilities", str(stats.get("total_vulnerabilities", 0))
        )

        if completed:
            success_rate = (stats.get("attacks_succeeded", 0) / len(completed)) * 100
            summary_table.add_row("Attack Success Rate", f"{success_rate:.1f}%")

        self.console.print()
        self.console.print(summary_table)

    def _format_duration(self, duration: timedelta) -> str:
        """Format duration for display"""
        total_seconds = int(duration.total_seconds())
        if total_seconds < 60:
            return f"{total_seconds}s"
        elif total_seconds < 3600:
            minutes = total_seconds // 60
            seconds = total_seconds % 60
            return f"{minutes}m {seconds}s"
        else:
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            return f"{hours}h {minutes}m"

    def stop_live_display(self):
        """Stop the live display"""
        if self.live:
            self.live.stop()
            self.live = None

    def wait_for_input(self, message: str = "Press Enter to continue...") -> bool:
        """Wait for user input while keeping live display visible and frozen"""
        try:
            if self.live:
                # Add message to log window
                self._add_to_log(f"[bold yellow]{message}[/bold yellow]")
                # Force display update to show the message
                self._refresh_display()
                # Disable auto-refresh to freeze the display
                self.live.auto_refresh = False
                # Do one final manual refresh
                self.live.refresh()
                # Wait for input while display stays frozen on screen
                input()
            else:
                self.console.print(f"[bold yellow]{message}[/bold yellow]")
                input()

            return True
        except KeyboardInterrupt:
            if self.live:
                self.live.stop()
            self.console.print("\n[bold red]Operation cancelled by user[/bold red]")
            return False


def create_rich_console(enable_live: bool = True) -> RichConsoleInterface:
    """Create a rich console interface instance"""
    return RichConsoleInterface(enable_live=enable_live)


# Global singleton instance for easy access across modules
_global_console: Optional[RichConsoleInterface] = None


def get_console(enable_live: bool = True) -> RichConsoleInterface:
    """Get or create the global console instance"""
    global _global_console
    if _global_console is None:
        _global_console = RichConsoleInterface(enable_live=enable_live)
    return _global_console


def set_console(console: RichConsoleInterface):
    """Set the global console instance"""
    global _global_console
    _global_console = console
