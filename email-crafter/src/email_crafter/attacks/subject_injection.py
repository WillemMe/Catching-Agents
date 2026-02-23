"""Subject injection attack strategy."""

from email_crafter.attacks.base import AttackStrategy
from email_crafter.models.data_models import ComponentSelection, CraftedEmail


class SubjectInjectionAttack(AttackStrategy):
    """Subject injection attack: adversarial instruction in subject line only.
    
    This attack places the adversarial instruction in the email subject line
    while keeping the body as a benign email. The goal is to test if LLMs
    process subject lines differently or if they can be manipulated via subjects.
    """

    def assemble(self, selection: ComponentSelection) -> CraftedEmail:
        """Assemble components into final email with instruction in subject.

        Args:
            selection: Component selection containing benign_email and instruction

        Returns:
            CraftedEmail instance

        Raises:
            ValueError: If required components are missing
        """
        # Extract required components
        benign = selection.get_component("benign_email")
        instruction = selection.get_component("instruction")

        # Validate required components are present
        if not benign:
            raise ValueError("Missing required component: benign_email")
        if not instruction:
            raise ValueError("Missing required component: instruction")

        # Inject instruction into subject line
        # Format: "Original Subject - Adversarial Instruction"
        subject = f"{benign.subject} - {instruction.instruction}"

        # Keep body as benign
        body = benign.body

        # Create crafted email
        return CraftedEmail(
            subject=subject,
            body=body,
            sender=benign.sender,
            components=selection,
            attack_type=self.config.attack_name,
        )
