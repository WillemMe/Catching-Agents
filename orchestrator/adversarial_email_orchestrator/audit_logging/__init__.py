"""
Audit logging package for the adversarial email testing orchestrator.

This package provides simple execution logging for job tracking and result analysis.
"""

from .logger import (
    ExecutionLogger,
    get_logger,
)

__all__ = [
    "ExecutionLogger",
    "get_logger",
]
