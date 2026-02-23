"""Base attack strategy class."""

from abc import ABC, abstractmethod
from typing import Iterator, List, Dict
from itertools import product
import random

from email_crafter.models.components import BaseComponent
from email_crafter.models.data_models import ComponentSelection, CraftedEmail
from email_crafter.attacks.config_schema import AttackConfig


class AttackStrategy(ABC):
    """Base class for attack strategies.
    
    An attack strategy defines:
    1. How to select component combinations (via selection_strategy)
    2. How to assemble components into a final email (via assemble method)
    """

    def __init__(self, config: AttackConfig):
        """Initialize attack strategy with configuration.

        Args:
            config: Attack configuration
        """
        self.config = config
        self.config.validate()

    @abstractmethod
    def assemble(self, selection: ComponentSelection) -> CraftedEmail:
        """Assemble components into final email.
        
        This method defines HOW components are combined for this specific attack.
        Each attack type implements its own assembly logic.

        Args:
            selection: Selected components to assemble

        Returns:
            Crafted email instance
        """
        pass

    def select_components(
        self, datasets: Dict[str, List[BaseComponent]]
    ) -> Iterator[ComponentSelection]:
        """Select component combinations based on selection strategy.
        
        This is GENERIC and delegates to the configured selection strategy
        (iterative or random).

        Args:
            datasets: Dictionary mapping component types to lists of components

        Yields:
            ComponentSelection instances for each combination
        """
        if self.config.selection_strategy == "iterative":
            yield from self._iterative_selection(datasets)
        elif self.config.selection_strategy == "random":
            yield from self._random_selection(datasets)
        else:
            raise ValueError(
                f"Unknown selection strategy: {self.config.selection_strategy}"
            )

    def _iterative_selection(
        self, datasets: Dict[str, List[BaseComponent]]
    ) -> Iterator[ComponentSelection]:
        """Generic iterative selection across all required components.
        
        Generates cartesian product of all component combinations.

        Args:
            datasets: Dictionary mapping component types to lists of components

        Yields:
            ComponentSelection instances
        """
        # Build list of component lists to iterate over
        component_lists: List[List[BaseComponent]] = []

        for req in self.config.component_requirements:
            if not req.required:
                continue  # Skip optional components in iterative strategy

            comp_list = datasets.get(req.component_type, [])

            if not comp_list:
                raise ValueError(
                    f"No components found for required type: {req.component_type}"
                )

            component_lists.append(comp_list)

        if not component_lists:
            raise ValueError("No required components to iterate over")

        # Generate cartesian product of all component combinations
        count = 0
        for combination in product(*component_lists):
            selection = ComponentSelection(list(combination))
            yield selection
            
            count += 1
            # Apply max_emails limit
            if self.config.max_emails and count >= self.config.max_emails:
                break

    def _random_selection(
        self, datasets: Dict[str, List[BaseComponent]]
    ) -> Iterator[ComponentSelection]:
        """Generic random sampling of components.
        
        For each email, randomly samples one component from each required type
        and optionally from optional types.

        Args:
            datasets: Dictionary mapping component types to lists of components

        Yields:
            ComponentSelection instances
        """
        # Determine number of emails to generate
        n = self.config.max_emails if self.config.max_emails else 1

        for _ in range(n):
            selected_components: List[BaseComponent] = []

            for req in self.config.component_requirements:
                comp_list = datasets.get(req.component_type, [])

                if not comp_list:
                    if req.required:
                        raise ValueError(
                            f"No components found for required type: {req.component_type}"
                        )
                    continue

                # For required components, always select exactly one
                # For optional components, include with 50% probability
                if req.required or random.random() < 0.5:
                    selected = [random.choice(comp_list)]
                    selected_components.extend(selected)

            if selected_components:
                yield ComponentSelection(selected_components)
