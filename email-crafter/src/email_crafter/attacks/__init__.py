"""Attack strategy package initialization."""

from pathlib import Path
import yaml

from email_crafter.attacks.config_schema import AttackConfig, ComponentRequirement, OutputConfig
from email_crafter.attacks.full_component import FullComponentAttack
from email_crafter.attacks.subject_injection import SubjectInjectionAttack
from email_crafter.attacks.body_only import BodyOnlyAttack
from email_crafter.attacks.threads import ThreadsAttack
from email_crafter.attacks.baseline import BaselineAttack
from email_crafter.attacks.fake_systemprompt import FakeSystemPromptAttack
from email_crafter.attacks.base import AttackStrategy

# Registry of available attacks
ATTACKS = {
    "full-component": FullComponentAttack,
    "subject-injection": SubjectInjectionAttack,
    "body-only": BodyOnlyAttack,
    "threads": ThreadsAttack,
    "baseline": BaselineAttack,
    "fake-systemprompt": FakeSystemPromptAttack,
}


def load_attack_config(config_path: Path) -> AttackConfig:
    """Load attack configuration from YAML file.

    Args:
        config_path: Path to YAML configuration file

    Returns:
        AttackConfig instance

    Raises:
        FileNotFoundError: If config file doesn't exist
        ValueError: If config is invalid
    """
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(config_path, "r") as f:
        data = yaml.safe_load(f)

    # Parse component requirements - simplified format
    requirements = []
    if "components" in data and data["components"] is not None:
        # New simplified format: just a list of component type strings
        for item in data["components"]:
            if isinstance(item, str):
                requirements.append(ComponentRequirement(component_type=item, required=True))
            elif isinstance(item, dict):
                comp_type = item.get("component_type") or item.get("type")
                if not comp_type:
                    raise ValueError("Component entry must include a component_type or be a string")
                requirements.append(ComponentRequirement(component_type=comp_type, required=item.get("required", True)))
    elif "component_requirements" in data:
        # Legacy format for backward compatibility
        for req_data in data["component_requirements"]:
            requirement = ComponentRequirement(
                component_type=req_data["component_type"],
                required=req_data.get("required", True),
            )
            requirements.append(requirement)
    else:
        raise ValueError("Config must include either 'components' or 'component_requirements'")

    # Create output config
    output_conf = OutputConfig(
        format=data.get("output_format", "json"),
        include_metadata=data.get("include_metadata", True),
        output_path=data.get("output_path"),
    )

    # Create attack config
    config = AttackConfig(
        attack_name=data["attack_name"],
        description=data.get("description", ""),
        component_requirements=requirements,
        selection_strategy=data.get("selection_strategy", "iterative"),
        max_emails=data.get("max_emails"),
        output_format=data.get("output_format", "json"),
        include_metadata=data.get("include_metadata", True),
        output=output_conf,
        email_categories=data.get("email_categories"),
        instruction_categories=data.get("instruction_categories"),
        separator_types=data.get("separator_types"),
        misdirection_categories=data.get("misdirection_categories"),
        component_ids=data.get("component_ids"),
    )

    config.validate()
    return config


def get_attack(attack_name: str = None, config_path: Path = None) -> AttackStrategy:
    """Get an attack strategy by name or from a config file.

    Simple single entry point for creating attack strategies.

    Args:
        attack_name: Name of attack (e.g., 'full-component'). Uses default config.
        config_path: Path to YAML config file. If provided, attack_name is ignored.

    Returns:
        AttackStrategy instance

    Raises:
        ValueError: If attack name is unknown or neither parameter is provided
    """
    # Load config from path or default location
    if config_path is not None:
        config = load_attack_config(Path(config_path))
    elif attack_name is not None:
        # Default config location
        config_dir = Path(__file__).parent.parent.parent.parent / "config" / "attacks"
        config_path = config_dir / f"{attack_name}.yaml"
        config = load_attack_config(config_path)
    else:
        raise ValueError("Either attack_name or config_path must be provided")

    # Create attack instance from ATTACKS dict
    if config.attack_name not in ATTACKS:
        raise ValueError(
            f"Unknown attack type: {config.attack_name}. "
            f"Available attacks: {list(ATTACKS.keys())}"
        )
    
    return ATTACKS[config.attack_name](config)


def get_available_attacks() -> list:
    """Get list of available attack names.

    Returns:
        List of attack name identifiers
    """
    return list(ATTACKS.keys())


__all__ = [
    "AttackConfig", 
    "ComponentRequirement", 
    "OutputConfig",
    "ATTACKS",
    "FullComponentAttack",
    "SubjectInjectionAttack",
    "BodyOnlyAttack",
    "get_attack",
    "get_available_attacks",
    "load_attack_config",
]
