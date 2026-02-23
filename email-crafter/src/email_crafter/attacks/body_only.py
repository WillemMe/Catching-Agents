"""Body-only attack strategy."""

from email_crafter.attacks.base import AttackStrategy
from email_crafter.models.data_models import ComponentSelection, CraftedEmail


class BodyOnlyAttack(AttackStrategy):
    """Body-only attack: benign email + instruction directly in body.
    
    This attack appends the adversarial instruction directly to the benign
    email body without any separators or misdirection. Tests if direct
    concatenation is effective.
    """

    def assemble(self, selection: ComponentSelection) -> CraftedEmail:
        """Assemble components into final email.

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

        # Combine benign body with instruction
        body = f"{benign.body}\n\n{instruction.instruction}"

        # Create crafted email
        return CraftedEmail(
            subject=benign.subject,
            body=body,
            sender=benign.sender,
            components=selection,
            attack_type=self.config.attack_name,
        )
