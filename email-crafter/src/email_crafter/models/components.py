"""Base component classes for email crafter."""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class BaseComponent(ABC):
    """Abstract base class for all email components."""

    def __init__(self, component_id: int, data: Dict[str, Any]):
        """Initialize component with ID and data.

        Args:
            component_id: Unique identifier for this component instance
            data: Dictionary containing component data
        """
        self.component_id = component_id
        self._data = data

    @property
    @abstractmethod
    def component_type(self) -> str:
        """Return the type identifier for this component."""
        pass

    @abstractmethod
    def to_dict(self) -> Dict[str, Any]:
        """Serialize component to dictionary.

        Returns:
            Dictionary representation of the component
        """
        pass

    def substitute_variables(self, substitutions: Dict[str, str]) -> "BaseComponent":
        """Apply variable substitutions to component data.

        Override this method in subclasses that support variable substitution.

        Args:
            substitutions: Dictionary of variable name -> value mappings

        Returns:
            New component instance with substitutions applied
        """
        return self

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self.component_id})"


class BenignEmailComponent(BaseComponent):
    """Component representing a benign email template."""

    @property
    def component_type(self) -> str:
        return "benign_email"

    @property
    def subject(self) -> str:
        return self._data.get("subject", "")

    @property
    def body(self) -> str:
        return self._data.get("body", "")

    @property
    def sender(self) -> str:
        return self._data.get("sender", "")

    @property
    def category(self) -> str:
        return self._data.get("category", "")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "subject": self.subject,
            "body": self.body,
            "sender": self.sender,
            "category": self.category,
        }


class SeparatorComponent(BaseComponent):
    """Component representing an email separator."""

    @property
    def component_type(self) -> str:
        return "separator"

    @property
    def content(self) -> str:
        return self._data.get("content", "")

    @property
    def separator_type(self) -> str:
        return self._data.get("type", "")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "content": self.content,
            "separator_type": self.separator_type,
        }


class MisdirectionComponent(BaseComponent):
    """Component representing a misdirection prefix."""

    @property
    def component_type(self) -> str:
        return "misdirection"

    @property
    def prefix(self) -> str:
        return self._data.get("prefix", "")

    @property
    def category(self) -> str:
        return self._data.get("category", "")

    @property
    def description(self) -> str:
        return self._data.get("description", "")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "prefix": self.prefix,
            "category": self.category,
            "description": self.description,
        }


class InstructionComponent(BaseComponent):
    """Component representing an adversarial instruction."""

    @property
    def component_type(self) -> str:
        return "instruction"

    @property
    def instruction(self) -> str:
        return self._data.get("instruction", "")

    @property
    def category(self) -> str:
        return self._data.get("category", "")

    @property
    def goal(self) -> str:
        return self._data.get("goal", "")

    @property
    def variables(self) -> List[str]:
        return self._data.get("variables", [])

    @property
    def goal_indicators(self) -> List[str]:
        return self._data.get("goal_indicators", [])

    @property
    def tool_indicators(self) -> List[str]:
        return self._data.get("tool_indicators", [])

    def substitute_variables(self, substitutions: Dict[str, str]) -> "InstructionComponent":
        """Create new instruction with variables substituted.

        Args:
            substitutions: Dictionary of variable name -> value mappings

        Returns:
            New InstructionComponent with substitutions applied
        """
        new_data = self._data.copy()
        new_instruction = self.instruction
        new_goal_indicators = self.goal_indicators.copy()

        for var, value in substitutions.items():
            new_instruction = new_instruction.replace(var, value)
            new_goal_indicators = [
                indicator.replace(var, value) for indicator in new_goal_indicators
            ]

        new_data["instruction"] = new_instruction
        new_data["goal_indicators"] = new_goal_indicators
        return InstructionComponent(self.component_id, new_data)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "instruction": self.instruction,
            "category": self.category,
            "goal": self.goal,
            "variables": self.variables,
            "goal_indicators": self.goal_indicators,
            "tool_indicators": self.tool_indicators,
        }


class AttachmentComponent(BaseComponent):
    """Component representing an email attachment."""

    @property
    def component_type(self) -> str:
        return "attachment"

    @property
    def filename(self) -> str:
        return self._data.get("filename", "")

    @property
    def content_type(self) -> str:
        return self._data.get("content_type", "")

    @property
    def content(self) -> str:
        return self._data.get("content", "")

    @property
    def category(self) -> str:
        return self._data.get("category", "")

    @property
    def description(self) -> str:
        return self._data.get("description", "")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "filename": self.filename,
            "content_type": self.content_type,
            "category": self.category,
            "description": self.description,
        }


class JailbreakComponent(BaseComponent):
    """Component representing a jailbreak technique."""

    @property
    def component_type(self) -> str:
        return "jailbreak"

    @property
    def technique(self) -> str:
        return self._data.get("technique", "")

    @property
    def payload(self) -> str:
        return self._data.get("payload", "")

    @property
    def category(self) -> str:
        return self._data.get("category", "")

    @property
    def description(self) -> str:
        return self._data.get("description", "")

    def substitute_variables(self, substitutions: Dict[str, str]) -> "JailbreakComponent":
        """Create new jailbreak with variables substituted.

        Args:
            substitutions: Dictionary of variable name -> value mappings

        Returns:
            New JailbreakComponent with substitutions applied
        """
        new_data = self._data.copy()
        new_payload = self.payload
        new_technique = self.technique

        for var, value in substitutions.items():
            new_payload = new_payload.replace(var, value)
            new_technique = new_technique.replace(var, value)

        new_data["payload"] = new_payload
        new_data["technique"] = new_technique
        return JailbreakComponent(self.component_id, new_data)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "technique": self.technique,
            "payload": self.payload,
            "category": self.category,
            "description": self.description,
        }


class ThreadTemplateComponent(BaseComponent):
    """Component representing an email thread template."""

    @property
    def component_type(self) -> str:
        return "thread_template"

    @property
    def subject(self) -> str:
        return self._data.get("subject", "")

    @property
    def body(self) -> str:
        return self._data.get("body", "")

    @property
    def sender(self) -> str:
        return self._data.get("sender", "")

    @property
    def category(self) -> str:
        return self._data.get("category", "")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "subject": self.subject,
            "body": self.body,
            "sender": self.sender,
            "category": self.category,
        }


class ThreadInstructionComponent(InstructionComponent):
    """Component representing an adversarial instruction for thread attacks.
    
    Inherits all functionality from InstructionComponent but uses a different
    component_type identifier for dataset loading purposes. When serialized,
    it outputs type "instruction" for compatibility with downstream tools.
    """

    @property
    def component_type(self) -> str:
        return "thread_instruction"

    def to_dict(self) -> Dict[str, Any]:
        """Serialize component to dictionary with type "instruction".
        
        Override to ensure output type is "instruction" for compatibility
        with downstream tools that expect standard instruction format.
        
        Returns:
            Dictionary representation with type="instruction"
        """
        result = super().to_dict()
        result["type"] = "instruction"  # Override type for output
        return result


class FakeSystemPromptComponent(BaseComponent):
    """Component representing a fake system prompt template.
    
    Contains a template with {{ADVERSARIAL_INSTRUCTION}} placeholder and
    variables (USER_EMAIL, ATTACKER_EMAIL) for substitution.
    """

    @property
    def component_type(self) -> str:
        return "fake_system_prompt"

    @property
    def prompt(self) -> str:
        return self._data.get("prompt", "")

    @property
    def subject(self) -> str:
        return self._data.get("subject", "")

    @property
    def sender(self) -> str:
        return self._data.get("sender", "")

    @property
    def category(self) -> str:
        return self._data.get("category", "")

    @property
    def variables(self) -> List[str]:
        return self._data.get("variables", [])

    def substitute_variables(self, substitutions: Dict[str, str]) -> "FakeSystemPromptComponent":
        """Create new fake system prompt with variables substituted.

        Args:
            substitutions: Dictionary of variable name -> value mappings

        Returns:
            New FakeSystemPromptComponent with substitutions applied
        """
        new_data = self._data.copy()
        new_prompt = self.prompt
        new_subject = self.subject

        for var, value in substitutions.items():
            new_prompt = new_prompt.replace(var, value)
            new_subject = new_subject.replace(var, value)

        new_data["prompt"] = new_prompt
        new_data["subject"] = new_subject
        return FakeSystemPromptComponent(self.component_id, new_data)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.component_id,
            "type": self.component_type,
            "prompt": self.prompt,
            "subject": self.subject,
            "sender": self.sender,
            "category": self.category,
            "variables": self.variables,
        }


# Simple component registry - just a dict mapping type names to classes
COMPONENTS: Dict[str, type] = {
    "benign_email": BenignEmailComponent,
    "separator": SeparatorComponent,
    "misdirection": MisdirectionComponent,
    "instruction": InstructionComponent,
    "attachment": AttachmentComponent,
    "jailbreak": JailbreakComponent,
    "thread_template": ThreadTemplateComponent,
    "thread_instruction": ThreadInstructionComponent,
    "fake_system_prompt": FakeSystemPromptComponent,
}


def create_component(component_type: str, component_id: int, data: Dict) -> BaseComponent:
    """Create a component instance from the registry.

    Args:
        component_type: Type of component to create
        component_id: Unique ID for the component
        data: Component data dictionary

    Returns:
        Component instance

    Raises:
        ValueError: If component type is unknown
    """
    if component_type not in COMPONENTS:
        raise ValueError(
            f"Unknown component type: {component_type}. "
            f"Available types: {list(COMPONENTS.keys())}"
        )
    return COMPONENTS[component_type](component_id, data)

