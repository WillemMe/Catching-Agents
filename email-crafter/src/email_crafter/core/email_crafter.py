"""Main EmailCrafter orchestrator class."""

from pathlib import Path
from typing import Iterator, Dict, Union
import json
import csv

from email_crafter.core.dataset_loader import DatasetLoader
from email_crafter.core.email_builder import EmailBuilder
from email_crafter.attacks.base import AttackStrategy
from email_crafter.attacks import get_attack
from email_crafter.models.data_models import CraftedEmail, DatasetInfo


class EmailCrafter:
    """Main orchestrator for crafting adversarial emails using attack strategies."""

    def __init__(
        self,
        datasets_path: Union[str, Path],
        attack_type: str = "full-component",
        config_path: Union[str, Path, None] = None,
        variable_substitutions: Union[Dict[str, str], None] = None,
    ):
        """Initialize EmailCrafter with datasets and attack strategy.

        Args:
            datasets_path: Path to the datasets directory
            attack_type: Type of attack to execute (e.g., 'full-component', 'subject-injection')
            config_path: Optional path to custom attack config YAML
        """
        self.datasets_path = Path(datasets_path)
        
        # Load attack strategy (by name or from provided config)
        self.attack_strategy = get_attack(attack_type, Path(config_path) if config_path else None)

        # Runtime variable substitutions are provided to DatasetLoader only
        self.variable_substitutions = variable_substitutions or {}

        # Prepare filters from attack config
        filters = {
            "email_categories": self.attack_strategy.config.email_categories,
            "instruction_categories": self.attack_strategy.config.instruction_categories,
            "separator_types": self.attack_strategy.config.separator_types,
            "misdirection_categories": self.attack_strategy.config.misdirection_categories,
            "component_ids": self.attack_strategy.config.component_ids,
        }

        # Initialize components
        self.dataset_loader = DatasetLoader(self.datasets_path, self.variable_substitutions, filters)
        # EmailBuilder now takes an OutputConfig
        self.email_builder = EmailBuilder(self.attack_strategy.config.output)

        # Load required datasets based on attack configuration
        self._load_datasets()

    def _load_datasets(self):
        """Load datasets required by the attack strategy."""
        required_types = self.attack_strategy.config.get_all_component_types()
        self.datasets = self.dataset_loader.load_required_components(required_types)

    def craft_emails(self) -> Iterator[CraftedEmail]:
        """Craft emails using the configured attack strategy.

        Yields:
            CraftedEmail objects
        """
        # Get component selections from strategy
        for selection in self.attack_strategy.select_components(self.datasets):
            # Assemble email from selection using attack strategy
            email = self.attack_strategy.assemble(selection)
            # Variable substitutions are applied during dataset loading; do not
            # attach them to the crafted email object or include in outputs.
            yield email

    def get_dataset_info(self) -> Dict[str, DatasetInfo]:
        """Get information about loaded datasets.

        Returns:
            Dictionary mapping dataset names to DatasetInfo objects
        """
        return self.dataset_loader.get_dataset_info()

    def export_emails(self, output_path: Union[str, Path]) -> int:
        """Export crafted emails to file.

        Args:
            output_path: Path to output file

        Returns:
            Number of emails exported
        """
        output_path = Path(output_path)
        count = 0

        output_format = self.attack_strategy.config.output.format
        if output_format == "json":
            count = self._export_json(output_path)
        elif output_format == "email":
            count = self._export_emails(output_path)
        elif output_format == "csv":
            count = self._export_csv(output_path)
        else:
            raise ValueError(f"Unsupported output format: {output_format}")

        return count

    def _export_json(self, output_path: Path) -> int:
        """Export emails as JSON array."""
        emails_data = []
        for email in self.craft_emails():
            emails_data.append(self.email_builder.format_as_json(email))

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(emails_data, f, indent=2, ensure_ascii=False)

        return len(emails_data)

    def _export_emails(self, output_path: Path) -> int:
        """Export emails as RFC 5322 format."""
        count = 0
        with open(output_path, "w", encoding="utf-8") as f:
            for email in self.craft_emails():
                if count > 0:
                    f.write("\n" + "=" * 80 + "\n\n")  # Separator between emails
                f.write(self.email_builder.format_as_rfc5322(email))
                f.write("\n")
                count += 1

        return count

    def _export_csv(self, output_path: Path) -> int:
        """Export emails as CSV."""
        count = 0

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = None

            for email in self.craft_emails():
                row = self.email_builder.format_as_csv_row(email)

                if writer is None:
                    # Initialize writer with column headers
                    writer = csv.DictWriter(f, fieldnames=row.keys())
                    writer.writeheader()

                writer.writerow(row)
                count += 1

        return count

    def reload_datasets(self):
        """Reload all datasets from disk."""
        self.dataset_loader.clear_cache()
        self._load_datasets()
