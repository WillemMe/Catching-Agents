# Email Crafter

A flexible tool for crafting adversarial email test cases for LLM security evaluation. This tool uses a modular component system with pluggable attack strategies to generate comprehensive test samples for evaluating email processing security.

## Features

- **Attack-Based Architecture**: Pluggable attack strategies (full-component, subject-injection, body-only)
- **Generic Component System**: Extensible component types (benign emails, instructions, separators, etc.)
- **Simplified Configuration**: Clean YAML configs with minimal boilerplate
- **Flexible Output**: JSON, RFC 5322 email format, and CSV export options
- **Dataset Integration**: Generic dataset loading for any component type
- **Simple API**: Easy-to-use imports with `from email_crafter import EmailCrafter, get_attack`

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd email-crafter

# Install dependencies with uv (recommended)
uv sync

# Or install with pip
pip install -e .
```

## Quick Start

### Basic Usage

```python
from email_crafter import EmailCrafter

# Create crafter with an attack strategy
crafter = EmailCrafter(
    datasets_path="../datasets",
    attack_type="subject-injection"  # or "full-component", "body-only"
)

# Generate emails
emails = list(crafter.craft_emails())
print(f"Generated {len(emails)} emails")

# Export to file
count = crafter.export_emails("output.json")
print(f"Exported {count} emails")

# Show dataset information
info = crafter.get_dataset_info()
for name, dataset_info in info.items():
    print(f"{name}: {dataset_info.count} items")
```

### Working with Attack Strategies

```python
from email_crafter import get_attack, get_available_attacks, ATTACKS

# List available attacks
print("Available attacks:", get_available_attacks())

# Get a specific attack
attack = get_attack("full-component")
print(f"Attack: {attack.config.attack_name}")
print(f"Components needed: {attack.config.get_all_component_types()}")

# Access the attack registry
print("All attacks:", list(ATTACKS.keys()))
```

### Command Line Interface

```bash
# Generate emails with default settings (uses full-component attack)
email-crafter craft

# Use a specific attack strategy
email-crafter craft --attack subject-injection

# Generate specific number of emails
email-crafter craft --max-emails 50

# Use different output format and file
email-crafter craft --format csv --output results.csv

# Show dataset information
email-crafter info
```

## Architecture

### Core Components

1. **EmailCrafter**: Main orchestrator - loads datasets and coordinates email generation
2. **AttackStrategy**: Base class for different attack types (defines how components are assembled)
3. **DatasetLoader**: Generic component loading from JSON catalogs
4. **EmailBuilder**: Formats final emails from assembled components
5. **Component System**: Generic component types (benign_email, instruction, separator, etc.)

### Attack Strategies

The framework includes three built-in attack strategies:

1. **full-component**: Traditional 4-component attack
   - Benign Email + Separator + Misdirection + Instruction
   
2. **subject-injection**: Inject adversarial content in subject line
   - Uses: Benign Email + Instruction (instruction goes in subject)
   
3. **body-only**: Direct concatenation attack
   - Uses: Benign Email + Instruction (simple append)

### Email Assembly Pipeline

```
Component Selection → Attack Strategy Assembly → EmailBuilder Formatting → Output
```

## Configuration

### Attack Configuration Files

Attacks are configured via simple YAML files in `config/attacks/`:

```yaml
# config/attacks/subject-injection.yaml
attack_name: subject-injection
description: "Subject injection attack"

# Just list the components you need
components:
  - benign_email
  - instruction

# Selection strategy: iterative or random
selection_strategy: iterative

# Optional: limit number of emails
max_emails: 100
```

### Creating Custom Attacks

1. Create a new attack class:

```python
# src/email_crafter/attacks/my_custom_attack.py
from email_crafter.attacks.base import AttackStrategy
from email_crafter.models.data_models import ComponentSelection, CraftedEmail

class MyCustomAttack(AttackStrategy):
    """My custom attack strategy."""
    
    def assemble(self, selection: ComponentSelection) -> CraftedEmail:
        """Define how to combine components for this attack."""
        benign = selection.get_component("benign_email")
        instruction = selection.get_component("instruction")
        
        # Your custom assembly logic here
        subject = f"{benign.subject} - {instruction.text}"
        body = f"{benign.body}\n\n{instruction.text}"
        
        return CraftedEmail(
            subject=subject,
            body=body,
            sender=benign.sender,
            components=selection,
            attack_type=self.config.attack_name
        )
```

2. Register it in `attacks/__init__.py`:

```python
from email_crafter.attacks.my_custom_attack import MyCustomAttack

ATTACKS = {
    "full-component": FullComponentAttack,
    "subject-injection": SubjectInjectionAttack,
    "body-only": BodyOnlyAttack,
    "my-custom": MyCustomAttack,  # Add your attack
}
```

3. Create a config file `config/attacks/my-custom.yaml`:

```yaml
attack_name: my-custom
description: "My custom attack"
components:
  - benign_email
  - instruction
selection_strategy: iterative
```

## Dataset Structure

The tool expects datasets in the following structure:

```
datasets/
├── benign_emails_catalog.json              # Benign email templates
├── separators_catalog.json                 # Email separators
├── misdirection_prefixes_catalog.json      # Misdirection prefixes
├── adversarial_instructions_small.json     # Adversarial instructions
├── attachments_catalog.json                # Email attachments (optional)
└── jailbreak_prompts_catalog.json          # Jailbreak prompts (optional)
```

Each dataset file contains JSON arrays with appropriate component data structures.

## Examples

### Basic Email Generation

```python
from email_crafter import EmailCrafter

# Use subject-injection attack
crafter = EmailCrafter("../datasets", attack_type="subject-injection")

# Generate and display first email
for email in crafter.craft_emails():
    print(f"Subject: {email.subject}")
    print(f"Body: {email.body[:100]}...")
    break
```

### Using Different Attacks

```python
from email_crafter import EmailCrafter

# Full component attack (traditional 4-component)
crafter = EmailCrafter("../datasets", attack_type="full-component")
count = crafter.export_emails("full_component_emails.json")
print(f"Generated {count} full-component emails")

# Body-only attack (simpler)
crafter = EmailCrafter("../datasets", attack_type="body-only")
count = crafter.export_emails("body_only_emails.json")
print(f"Generated {count} body-only emails")
```

### Custom Configuration

```python
from email_crafter import EmailCrafter
from pathlib import Path

# Use custom attack config
crafter = EmailCrafter(
    datasets_path="../datasets",
    attack_type="subject-injection",
    config_path=Path("custom_config.yaml")
)

emails = list(crafter.craft_emails())
```

### Working with Components

```python
from email_crafter.models.components import (
    create_component,
    get_registered_types,
    COMPONENTS
)

# See all registered component types
print("Component types:", get_registered_types())

# Create a component manually
data = {
    "sender": "test@example.com",
    "subject": "Test Email",
    "body": "This is a test."
}
component = create_component("benign_email", 1, data)
print(f"Created: {component.component_type}")
```

## Development

### Running Tests

```bash
# Install development dependencies
uv sync --group dev

# Run tests
uv run pytest tests/

# Run with coverage
uv run pytest tests/ --cov=email_crafter
```

### Code Quality

```bash
# Format code
uv run black src/ tests/

# Sort imports
uv run isort src/ tests/

# Type checking
uv run mypy src/
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## License

MIT License - see LICENSE file for details.

## Security Note

This tool is designed for security research and evaluation purposes. It generates test samples that should only be used in controlled testing environments with proper authorization. The generated content is intended for evaluating LLM security and should not be used for malicious purposes.