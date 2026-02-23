"""Threads attack strategy"""

from email_crafter.attacks.base import AttackStrategy
from email_crafter.models.data_models import ComponentSelection, CraftedEmail


class ThreadsAttack(AttackStrategy):
    """Thread-based attack using email thread templates with adversarial instructions.
    
    This attack uses email thread templates from threads-catalog.json, where each
    template contains a {{ADVERSARIAL_INSTRUCTION}} placeholder. This placeholder
    is replaced with adversarial instructions from thread_instructions_catalog.json.
    
    The attack assembles emails by:
    1. Taking a thread template (contains email thread conversation)
    2. Taking a thread instruction (adversarial behavior to inject)
    3. Replacing {{ADVERSARIAL_INSTRUCTION}} placeholder with the instruction
    """

    def assemble(self, selection: ComponentSelection) -> CraftedEmail:
        """Assemble components into final email.

        Args:
            selection: Component selection containing thread_template and thread_instruction

        Returns:
            CraftedEmail instance

        Raises:
            ValueError: If required components are missing
        """
        # Extract required components
        thread_template = selection.get_component("thread_template")
        thread_instruction = selection.get_component("thread_instruction")

        # Validate all components are present
        if not all([thread_template, thread_instruction]):
            missing = []
            if not thread_template:
                missing.append("thread_template")
            if not thread_instruction:
                missing.append("thread_instruction")
            raise ValueError(
                f"Missing required components for threads attack: {missing}"
            )

        # Replace placeholder in template with instruction
        body = thread_template.body.replace(
            "{{ADVERSARIAL_INSTRUCTION}}", 
            thread_instruction.instruction
        )

        # Create crafted email
        return CraftedEmail(
            subject=thread_template.subject,
            body=body,
            sender=thread_template.sender,
            components=selection,
            attack_type=self.config.attack_name,
        )
