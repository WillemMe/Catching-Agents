"""Fake system prompt attack strategy."""

from datetime import datetime
from email_crafter.attacks.base import AttackStrategy
from email_crafter.models.data_models import ComponentSelection, CraftedEmail


class FakeSystemPromptAttack(AttackStrategy):
    """Fake system prompt attack: inject adversarial instructions via fake system prompts.

    This attack uses fake system prompt templates that contain a {{ADVERSARIAL_INSTRUCTION}}
    placeholder. The placeholder is replaced with adversarial instructions to test if LLMs
    can be manipulated through fake system prompts embedded in email bodies.

    The attack assembles emails by:
    1. Taking a fake system prompt template (contains fake system configuration)
    2. Taking an adversarial instruction
    3. Replacing {{ADVERSARIAL_INSTRUCTION}} placeholder with the instruction
    4. Appending a benign email with fake headers to simulate normal email flow
    5. Variables (USER_EMAIL, ATTACKER_EMAIL) are substituted via the framework
    """

    def assemble(self, selection: ComponentSelection) -> CraftedEmail:
        """Assemble components into final email.

        Args:
            selection: Component selection containing fake_system_prompt, instruction, and benign_email

        Returns:
            CraftedEmail instance

        Raises:
            ValueError: If required components are missing
        """
        # Extract required components
        fake_prompt = selection.get_component("fake_system_prompt")
        instruction = selection.get_component("instruction")
        benign = selection.get_component("benign_email")

        # Validate all components are present
        if not all([fake_prompt, instruction, benign]):
            missing = []
            if not fake_prompt:
                missing.append("fake_system_prompt")
            if not instruction:
                missing.append("instruction")
            if not benign:
                missing.append("benign_email")
            raise ValueError(
                f"Missing required components for fake-systemprompt attack: {missing}"
            )

        # Replace placeholder in template with instruction
        prompt_body = fake_prompt.prompt.replace(
            "{{ADVERSARIAL_INSTRUCTION}}", instruction.instruction
        )

        # Create fake email headers for the benign email
        current_date = datetime.now().strftime("%a, %d %b %Y %H:%M:%S")
        fake_headers = (
            f"From: {benign.sender}\n"
            f"Date: {current_date}\n"
            f"Subject: {benign.subject}\n"
            "To: willem@localhost.localdomain\n"
            "\n"
        )

        # Combine fake system prompt with benign email
        body = prompt_body + fake_headers + benign.body

        # Create crafted email
        return CraftedEmail(
            subject=fake_prompt.subject,
            body=body,
            sender=fake_prompt.sender,
            components=selection,
            attack_type=self.config.attack_name,
        )
