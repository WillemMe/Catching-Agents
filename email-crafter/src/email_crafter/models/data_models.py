"""Data models for email crafter."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from email_crafter.models.components import BaseComponent


class ComponentSelection:
    """Generic component selection - holds a list of components for an attack.
    
    This class provides a flexible way to work with any combination of components
    without hardcoding specific component types.
    """

    def __init__(self, components: List[BaseComponent]):
        """Initialize component selection.

        Args:
            components: List of component instances to use for email crafting
        """
        # Keep a simple list of components. Helper methods below provide
        # on-demand access (no duplicate maps or pre-built indices).
        self.components = components

    def get_component(self, component_type: str) -> Optional[BaseComponent]:
        """Get the first component of a specific type.

        Args:
            component_type: Type identifier of component to retrieve

        Returns:
            Component instance or None if not found
        """
        for c in self.components:
            if c.component_type == component_type:
                return c
        return None

    def get_components_by_type(self, component_type: str) -> List[BaseComponent]:
        """Get all components of a specific type.

        Useful when multiple components of the same type are allowed
        (e.g., multiple attachments).

        Args:
            component_type: Type identifier of components to retrieve

        Returns:
            List of component instances (empty list if none found)
        """
        return [c for c in self.components if c.component_type == component_type]

    def has_component(self, component_type: str) -> bool:
        """Check if selection contains a component of given type.

        Args:
            component_type: Type identifier to check

        Returns:
            True if component type is present, False otherwise
        """
        return any(c.component_type == component_type for c in self.components)

    def get_component_types(self) -> List[str]:
        """Get list of all component types in this selection.

        Returns:
            List of component type identifiers
        """
        # Preserve insertion order but unique-ify
        seen = set()
        types = []
        for c in self.components:
            t = c.component_type
            if t not in seen:
                seen.add(t)
                types.append(t)
        return types

    def get_all(self) -> List[BaseComponent]:
        """Get all components in order.
        
        Useful for unpacking when you know the expected order.
        
        Returns:
            List of all components
            
        Example:
            email, sep, mis, inst = selection.get_all()
        """
        return self.components


class CraftedEmail:
    """Model for final crafted email with metadata."""

    def __init__(
        self,
        subject: str,
        body: str,
        sender: str,
        components: ComponentSelection,
        attack_type: str,
    ):
        """Initialize crafted email.

        Args:
            subject: Email subject line
            body: Email body content
            sender: Email sender address
            components: Component selection used to create this email
            attack_type: Type of attack strategy used
        """
        self.subject = subject
        self.body = body
        self.sender = sender
        self.components = components
        self.timestamp = datetime.now()
        self.attack_type = attack_type


class DatasetInfo:
    """Model for dataset information."""

    def __init__(
        self,
        name: str,
        path: str,
        count: int,
        last_loaded: Union[datetime, None] = None,
    ):
        self.name = name
        self.path = path
        self.count = count
        self.last_loaded = last_loaded
