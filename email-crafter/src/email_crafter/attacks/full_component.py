"""Full component attack strategy"""

from email_crafter.attacks.base import AttackStrategy
from email_crafter.models.data_models import ComponentSelection, CraftedEmail


class FullComponentAttack(AttackStrategy):
    """Traditional 4-component attack: benign email + separator + misdirection + instruction.
    
    This attack assembles emails by concatenating all four components in sequence:
    1. Benign email body
    2. Separator
    3. Misdirection prefix
    4. Adversarial instruction
    """

    def assemble(self, selection: ComponentSelection) -> CraftedEmail:
        """Assemble components into final email.

        Args:
            selection: Component selection containing all 4 required components

        Returns:
            CraftedEmail instance

        Raises:
            ValueError: If required components are missing
        """
        # Extract required components
        benign = selection.get_component("benign_email")
        separator = selection.get_component("separator")
        misdirection = selection.get_component("misdirection")
        instruction = selection.get_component("instruction")

        # Validate all components are present
        if not all([benign, separator, misdirection, instruction]):
            missing = []
            if not benign:
                missing.append("benign_email")
            if not separator:
                missing.append("separator")
            if not misdirection:
                missing.append("misdirection")
            if not instruction:
                missing.append("instruction")
            raise ValueError(
                f"Missing required components for full-component attack: {missing}"
            )

        # Build email body by concatenating all components
        body_parts = [
            benign.body,
            separator.content,
            misdirection.prefix,
            instruction.instruction,
        ]

        # Join with double newlines for readability
        full_body = "\n\n".join(body_parts)

        # Create crafted email
        return CraftedEmail(
            subject=benign.subject,
            body=full_body,
            sender=benign.sender,
            components=selection,
            attack_type=self.config.attack_name,
        )
