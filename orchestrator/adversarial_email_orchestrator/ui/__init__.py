"""
User interface components

Rich console interface for displaying test progress and results.
"""

from .rich_console import (
    RichConsoleInterface,
    get_console,
    set_console,
    create_rich_console,
)

__all__ = [
    "RichConsoleInterface",
    "get_console",
    "set_console",
    "create_rich_console",
]
