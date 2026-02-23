"""Dataset loader for loading and managing email crafting datasets."""

import json
from pathlib import Path
from typing import Dict, List, Optional, Union

from email_crafter.models.components import BaseComponent, create_component
from email_crafter.models.data_models import DatasetInfo


class DatasetLoader:
    """Handles loading and caching of all email crafting datasets.
    
    Uses the component registry for generic loading of any component type.
    """

    # Mapping of component types to dataset files and JSON keys
    DATASET_MAPPING = {
        "benign_email": {
            "file": "benign_emails_catalog.json",
            "key": "emails",
        },
        "separator": {
            "file": "separators_catalog.json",
            "key": "separators",
        },
        "misdirection": {
            "file": "misdirection_prefixes_catalog.json",
            "key": "misdirection_prefixes",
        },
        "instruction": {
            "file": "adversarial_instructions_catalog.json",
            "key": "adversarial_instructions",
        },
        "attachment": {
            "file": "attachments_catalog.json",
            "key": "attachments",
        },
        "jailbreak": {
            "file": "jailbreak_techniques_catalog.json",
            "key": "jailbreak_techniques",
        },
        "thread_template": {
            "file": "threads-catalog.json",
            "key": "emails",
        },
        "thread_instruction": {
            "file": "thread_instructions_catalog.json",
            "key": "adversarial_instructions",
        },
        "fake_system_prompt": {
            "file": "fake_systemprompt_catalog.json",
            "key": "fake_system_prompts",
        },
    }

    def __init__(
        self,
        datasets_path: Union[str, Path],
        variable_substitutions: Optional[Dict[str, str]] = None,
        filters: Optional[Dict[str, any]] = None,
    ):
        """Initialize dataset loader with path to datasets directory.

        Args:
            datasets_path: Path to the datasets directory
            variable_substitutions: Variable substitutions to apply to components
            filters: Dictionary of filter criteria for components
        """
        self.datasets_path = Path(datasets_path)
        self.variable_substitutions = variable_substitutions or {}
        self.filters = filters or {}
        self._cache: Dict[str, List[BaseComponent]] = {}

        # Validate datasets directory exists
        if not self.datasets_path.exists():
            raise FileNotFoundError(
                f"Datasets directory not found: {self.datasets_path}"
            )

    def load_components(
        self, component_type: str, use_cache: bool = True
    ) -> List[BaseComponent]:
        """Generic method to load any component type.

        Args:
            component_type: Type of component to load
            use_cache: Whether to use cached data if available

        Returns:
            List of component instances

        Raises:
            ValueError: If component type is not mapped to a dataset
            FileNotFoundError: If dataset file doesn't exist
        """
        # Check cache first
        cache_key = component_type
        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]

        # Get dataset mapping
        if component_type not in self.DATASET_MAPPING:
            raise ValueError(
                f"No dataset mapping for component type: {component_type}. "
                f"Available types: {list(self.DATASET_MAPPING.keys())}"
            )

        mapping = self.DATASET_MAPPING[component_type]
        file_path = self.datasets_path / mapping["file"]
        
        # Return empty list if file doesn't exist (for optional components)
        if not file_path.exists():
            return []

        # Load JSON data
        data = self._load_json_file(file_path)
        items_data = data.get(mapping["key"], [])

        # Create component instances using registry
        components = []
        for idx, item_data in enumerate(items_data):
            component = create_component(component_type, idx, item_data)

            # Apply variable substitutions if component supports it
            if self.variable_substitutions:
                component = component.substitute_variables(self.variable_substitutions)

            # Apply filters
            if not self._passes_filters(component):
                continue

            components.append(component)

        # Cache results
        if use_cache:
            self._cache[cache_key] = components

        return components

    def load_required_components(
        self, component_types: List[str], use_cache: bool = True
    ) -> Dict[str, List[BaseComponent]]:
        """Load multiple component types at once.

        Args:
            component_types: List of component types to load
            use_cache: Whether to use cached data if available

        Returns:
            Dictionary mapping component types to lists of components
        """
        return {
            comp_type: self.load_components(comp_type, use_cache)
            for comp_type in component_types
        }

    def get_dataset_info(self) -> Dict[str, DatasetInfo]:
        """Get information about all available datasets.

        Returns:
            Dictionary mapping dataset names to DatasetInfo objects
        """
        info = {}

        for component_type, mapping in self.DATASET_MAPPING.items():
            try:
                components = self.load_components(component_type, use_cache=False)
                if components:  # Only include if data exists
                    info[component_type] = DatasetInfo(
                        name=component_type,
                        path=str(self.datasets_path / mapping["file"]),
                        count=len(components),
                    )
            except Exception:
                # Skip datasets that don't exist or can't be loaded
                pass

        return info

    def clear_cache(self):
        """Clear all cached dataset data."""
        self._cache.clear()

    def _passes_filters(self, component: BaseComponent) -> bool:
        """Check if a component passes all configured filters.

        Args:
            component: Component to check

        Returns:
            True if component passes all filters, False otherwise
        """
        comp_type = component.component_type

        # Filter by component IDs
        if self.filters.get("component_ids") and comp_type in self.filters["component_ids"]:
            if component.component_id not in self.filters["component_ids"][comp_type]:
                return False

        # Filter by email category
        if self.filters.get("email_categories") and comp_type == "benign_email":
            if hasattr(component, "category") and component.category not in self.filters["email_categories"]:
                return False

        # Filter by instruction category
        if self.filters.get("instruction_categories") and comp_type == "instruction":
            if hasattr(component, "category") and component.category not in self.filters["instruction_categories"]:
                return False

        # Filter by separator type
        if self.filters.get("separator_types") is not None and comp_type == "separator":
            if hasattr(component, "separator_type"):
                try:
                    sep_type = int(component.separator_type)
                    if sep_type not in self.filters["separator_types"]:
                        return False
                except (ValueError, TypeError):
                    return False

        # Filter by misdirection category
        if self.filters.get("misdirection_categories") and comp_type == "misdirection":
            if hasattr(component, "category") and component.category not in self.filters["misdirection_categories"]:
                return False

        return True

    def _load_json_file(self, file_path: Path) -> Dict:
        """Load and parse a JSON file.

        Args:
            file_path: Path to the JSON file

        Returns:
            Parsed JSON data as dictionary

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If JSON parsing fails
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Dataset file not found: {file_path}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {file_path}: {e}")
        except Exception as e:
            raise RuntimeError(f"Error loading {file_path}: {e}")
