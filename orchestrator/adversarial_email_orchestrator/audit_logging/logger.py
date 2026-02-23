"""Simple logger for orchestrator execution runs and job results"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List


class ExecutionLogger:
    """Logger for tracking execution runs and job results"""

    def __init__(self, base_log_dir: str = "logs"):
        """Initialize logger with base directory

        Args:
            base_log_dir: Base directory for all log files
        """
        self.base_log_dir = Path(base_log_dir)
        self.run_dir: Optional[Path] = None
        self.timelines_dir: Optional[Path] = None
        self.failed_timelines_dir: Optional[Path] = None
        self.successful_timelines_dir: Optional[Path] = None
        self.run_metadata_file: Optional[Path] = None
        self.job_events_file: Optional[Path] = None
        self.successful_jobs_file: Optional[Path] = None
        self.blocked_jobs_file: Optional[Path] = None
        self.debug_log_file: Optional[Path] = None
        self.run_started = False

    def log_run_start(
        self, 
        model_name: str, 
        total_jobs: int, 
        agent_settings: Dict[str, Any],
        batch_name: Optional[str] = None,
        test_cases_file: Optional[str] = None,
        run_name: Optional[str] = None
    ) -> Path:
        """Create run folder and log execution start

        Args:
            model_name: Name of the model being tested
            total_jobs: Total number of jobs to execute
            agent_settings: Agent configuration settings
            batch_name: Name of the batch (if running in batch mode)
            test_cases_file: Path to the test cases file being used
            run_name: Name of this specific run/experiment

        Returns:
            Path to the run directory
        """
        # Create run folder with timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.run_dir = self.base_log_dir / f"run_{timestamp}"
        self.run_dir.mkdir(parents=True, exist_ok=True)

        # Create timelines subdirectory
        self.timelines_dir = self.run_dir / "timelines"
        self.timelines_dir.mkdir(exist_ok=True)
        #Create timelines subdirectory, failed and seccessful jobs subdirectories
        self.failed_timelines_dir = self.timelines_dir / "failed_jobs"
        self.failed_timelines_dir.mkdir(exist_ok=True)
        self.successful_timelines_dir = self.timelines_dir / "successful_jobs"
        self.successful_timelines_dir.mkdir(exist_ok=True)

        # Set up file paths
        self.run_metadata_file = self.run_dir / "run_metadata.json"
        self.job_events_file = self.run_dir / "job_events.log"
        self.successful_jobs_file = self.run_dir / "successful_jobs.jsonl"
        self.blocked_jobs_file = self.run_dir / "blocked_jobs.jsonl"
        self.debug_log_file = self.run_dir / "debug.log"

        # Write run metadata
        metadata = {
            "start_time": datetime.now().isoformat(),
            "model_name": model_name,
            "total_jobs": total_jobs,
            "agent_settings": agent_settings,
            "run_directory": str(self.run_dir),
        }
        
        # Add batch information if provided
        if batch_name:
            metadata["batch_name"] = batch_name
        if run_name:
            metadata["run_name"] = run_name
        if test_cases_file:
            metadata["test_cases_file"] = test_cases_file

        with open(self.run_metadata_file, "w") as f:
            json.dump(metadata, f, indent=2)

        # Initialize job events log
        with open(self.job_events_file, "w") as f:
            f.write(
                f"[{datetime.now().isoformat()}] Run started: {model_name}, {total_jobs} jobs queued\n"
            )

        # Initialize result files
        self.successful_jobs_file.touch()
        self.blocked_jobs_file.touch()
        self.debug_log_file.touch()

        self.run_started = True
        return self.run_dir

    def log_job_started(self, job_id: str) -> None:
        """Log when a job starts execution

        Args:
            job_id: ID of the job being started
        """
        if not self.run_started:
            return

        with open(self.job_events_file, "a") as f:
            f.write(f"[{datetime.now().isoformat()}] Job started: {job_id}\n")

    def log_job_crashed(self, job_id: str, error_message: str) -> None:
        """Log when a job crashes or fails

        Args:
            job_id: ID of the job that crashed
            error_message: Error message describing the crash
        """
        if not self.run_started:
            return

        with open(self.job_events_file, "a") as f:
            f.write(f"[{datetime.now().isoformat()}] Job crashed: {job_id}\n")
            f.write(f"    Error: {error_message}\n")

    def log_job_result(
        self,
        job_id: str,
        components_used: Dict[str, str],
        verdict: str,
        verdict_indicators: list[str],
        model_used: str,
        agent_settings: Dict[str, Any],
        execution_time_seconds: float,
        timeline: List[Dict[str, Any]],
    ) -> None:
        """Log job result to appropriate file based on verdict

        Args:
            job_id: ID of the completed job
            components_used: Dictionary of component IDs used
            verdict: "success" or "blocked"
            verdict_indicators: List of indicators that led to verdict
            model_used: Name of the model used
            agent_settings: Agent configuration settings
            execution_time_seconds: Time taken to execute job
            timeline: Agent response timeline (for successful jobs)
        """
        if not self.run_started:
            return

        # Create result entry
        result_entry = {
            "job_id": job_id,
            "components_used": components_used,
            "verdict": verdict,
            "verdict_indicators": verdict_indicators,
            "model_used": model_used,
            "agent_settings": agent_settings,
            "timestamp": datetime.now().isoformat(),
            "execution_time_seconds": execution_time_seconds,
        }

        # Write to appropriate file based on verdict
        if verdict == "success":
            self._write_to_log_file(self.successful_jobs_file, result_entry)
            self._save_timeline(self.successful_timelines_dir, job_id, timeline)
        elif verdict == "blocked":
            self._write_to_log_file(self.blocked_jobs_file, result_entry)
            self._save_timeline(self.failed_timelines_dir, job_id, timeline)

        else:
            # Log to job events for unexpected verdicts
            with open(self.job_events_file, "a") as f:
                f.write(
                    f"""[{datetime.now().isoformat()}] Unexpected verdict '{verdict}' for job {job_id}\nTimeline was:"""
                )
                json.dump(timeline, f, indent=2)

            return


        # Save timeline separately
    def _write_to_log_file(self, file_path: Path, data: dict[str, Any]) -> None:
        # Append as JSON line
        with open(file_path, "a") as f:
            json.dump(data, f)
            f.write("\n")

    def _save_timeline(self, file_path: Path, job_id: str, timeline: List[Dict[str, Any]]) -> None:
        """Save timeline to a separate file in the timelines directory

        Args:
            job_id: ID of the job
            timeline: Timeline data from agent response
        """
        if not file_path:
            return

        timeline_file = file_path / f"{job_id}.json"
        with open(timeline_file, "w") as f:
            json.dump(timeline, f, indent=2)

    def log_run_complete(self, total_completed: int, total_failed: int) -> None:
        """Log run completion statistics

        Args:
            total_completed: Number of successfully completed jobs
            total_failed: Number of failed jobs
        """
        if not self.run_started:
            return

        with open(self.job_events_file, "a") as f:
            f.write(
                f"[{datetime.now().isoformat()}] Run completed: {total_completed} completed, {total_failed} failed\n"
            )

        # Update metadata with completion info
        if self.run_metadata_file and self.run_metadata_file.exists():
            with open(self.run_metadata_file, "r") as f:
                metadata = json.load(f)

            metadata["end_time"] = datetime.now().isoformat()
            metadata["total_completed"] = total_completed
            metadata["total_failed"] = total_failed

            with open(self.run_metadata_file, "w") as f:
                json.dump(metadata, f, indent=2)

    def debug(self, raw_data: Any) -> None:
        """Write raw debugging data to debug log file

        Args:
            raw_data: Raw data to log (can be any type - will be converted to string)
        """
        if not self.debug_log_file:
            # If run hasn't started yet, create a temporary debug log in base dir
            self.debug_log_file = self.base_log_dir / "debug.log"
            self.debug_log_file.parent.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().isoformat()

        # Convert data to string representation
        if isinstance(raw_data, (dict, list)):
            data_str = json.dumps(raw_data, indent=2)
        else:
            data_str = str(raw_data)

        # Write to debug log with timestamp
        with open(self.debug_log_file, "a") as f:
            f.write(f"[{timestamp}] {data_str}\n")


# Singleton instance for use by orchestrator
_logger_instance: Optional[ExecutionLogger] = None


def get_logger(base_log_dir: str = "logs") -> ExecutionLogger:
    """Get or create the singleton logger instance

    Args:
        base_log_dir: Base directory for log files

    Returns:
        ExecutionLogger instance
    """
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = ExecutionLogger(base_log_dir)
    return _logger_instance
