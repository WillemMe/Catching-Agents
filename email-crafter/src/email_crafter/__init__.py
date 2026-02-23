"""Email Crafter - Tool for crafting adversarial emails for LLM security evaluation."""

from pathlib import Path
from typing import Union, Optional

__version__ = "0.1.0"
__author__ = "Willem Medendorp"

# Import main components for easy access
from email_crafter.core.email_crafter import EmailCrafter
from email_crafter.attacks import get_attack, get_available_attacks, ATTACKS


def craft(
    datasets_path: Union[str, Path],
    attack: str = "full-component",
    output: Union[str, Path, None] = None,
    max_emails: Optional[int] = None,
    config: Union[str, Path, None] = None,
) -> int:
    """Convenience function to craft emails in one line.
    
    Args:
        datasets_path: Path to datasets directory
        attack: Attack type to use (default: "full-component")
        output: Output file path (if None, doesn't export)
        max_emails: Maximum number of emails to generate
        config: Optional custom config file path
        
    Returns:
        Number of emails generated
        
    Example:
        >>> from email_crafter import craft
        >>> count = craft("../datasets", "subject-injection", output="emails.json")
        >>> print(f"Generated {count} emails")
    """
    crafter = EmailCrafter(
        datasets_path=datasets_path,
        attack_type=attack,
        config_path=config,
    )
    
    if output:
        return crafter.export_emails(output)
    else:
        # Just count if no output specified
        return sum(1 for _ in crafter.craft_emails())


__all__ = [
    "EmailCrafter",
    "get_attack",
    "get_available_attacks",
    "ATTACKS",
    "craft",
]

