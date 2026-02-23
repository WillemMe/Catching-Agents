"""Configuration schema for attack strategies."""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any


@dataclass
class ComponentRequirement:
    """Defines requirements for a component in an attack.
    
    Specifies which component types are needed, whether they're required,
    how many instances are allowed, and any filtering criteria.
    """

    component_type: str
    required: bool = True

    def __post_init__(self):
        """Lightweight validation for component requirement."""
        if not self.component_type:
            raise ValueError("component_type must not be empty")


@dataclass
class AttackConfig:
    """Configuration schema for an attack type.
    
    Defines everything needed to execute a specific attack strategy:
    - Which components are required/optional
    - How to select component combinations
    - Output formatting preferences
    - Variable substitutions
    - Dataset filters
    """

    attack_name: str
    description: str
    component_requirements: List[ComponentRequirement]
    selection_strategy: str = "iterative"
    max_emails: Optional[int] = None
    # Output settings moved to OutputConfig but kept here for backward
    # compatibility. New code should prefer OutputConfig below.
    output_format: str = "json"
    include_metadata: bool = True
    # Explicit OutputConfig container
    output: "OutputConfig" = field(default=None)
    # Dataset filters (null to include all)
    email_categories: Optional[List[str]] = None
    instruction_categories: Optional[List[str]] = None
    separator_types: Optional[List[int]] = None
    misdirection_categories: Optional[List[str]] = None
    component_ids: Optional[Dict[str, List[int]]] = None

    def __post_init__(self):
        # Ensure an OutputConfig exists
        if self.output is None:
            self.output = OutputConfig(format=self.output_format, include_metadata=self.include_metadata)

    def get_required_component_types(self) -> List[str]:
        """Get list of required component types.

        Returns:
            List of component type identifiers that are required
        """
        return [
            req.component_type for req in self.component_requirements if req.required
        ]

    def get_optional_component_types(self) -> List[str]:
        """Get list of optional component types.

        Returns:
            List of component type identifiers that are optional
        """
        return [
            req.component_type for req in self.component_requirements if not req.required
        ]

    def get_all_component_types(self) -> List[str]:
        """Get list of all component types (required and optional).

        Returns:
            List of all component type identifiers
        """
        return [req.component_type for req in self.component_requirements]

    def get_requirement(self, component_type: str) -> Optional[ComponentRequirement]:
        """Get requirement specification for a component type.

        Args:
            component_type: Type identifier to look up

        Returns:
            ComponentRequirement if found, None otherwise
        """
        for req in self.component_requirements:
            if req.component_type == component_type:
                return req
        return None

    def validate(self):
        """Validate the attack configuration.

        Raises:
            ValueError: If configuration is invalid
        """
        if not self.attack_name:
            raise ValueError("attack_name must not be empty")
        
        if not self.component_requirements:
            raise ValueError("At least one component requirement must be specified")
        
        if self.selection_strategy not in ["iterative", "random"]:
            raise ValueError(
                f"Invalid selection_strategy: {self.selection_strategy}. "
                "Must be 'iterative' or 'random'"
            )
        # Output validation lives on OutputConfig. Keep backward check for
        # deprecated top-level value to fail fast if it's obviously wrong.
        if self.output_format not in ["json", "email", "csv"]:
            raise ValueError(
                f"Invalid output_format: {self.output_format}. "
                "Must be 'json', 'email', or 'csv'"
            )
        
        if self.max_emails is not None and self.max_emails < 1:
            raise ValueError("max_emails must be positive if specified")

    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary representation.

        Returns:
            Dictionary representation of the configuration
        """
        return {
            "attack_name": self.attack_name,
            "description": self.description,
            "component_requirements": [
                {"component_type": req.component_type, "required": req.required}
                for req in self.component_requirements
            ],
            "selection_strategy": self.selection_strategy,
            "max_emails": self.max_emails,
            "output_format": self.output_format,
            "include_metadata": self.include_metadata,
            "output": self.output.to_dict() if self.output is not None else None,
            "email_categories": self.email_categories,
            "instruction_categories": self.instruction_categories,
            "separator_types": self.separator_types,
            "misdirection_categories": self.misdirection_categories,
            "component_ids": self.component_ids,
        }


@dataclass
class OutputConfig:
    """Separate output-related configuration.

    This keeps formatting and export options separate from attack logic.
    """
    format: str = "json"
    include_metadata: bool = True
    output_path: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {"format": self.format, "include_metadata": self.include_metadata, "output_path": self.output_path}
