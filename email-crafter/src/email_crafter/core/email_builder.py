"""Email builder for assembling crafted emails from components."""

from typing import Dict, Any
from email.mime.text import MIMEText

from email_crafter.models.data_models import CraftedEmail
from email_crafter.attacks.config_schema import OutputConfig


class EmailBuilder:
    """Builds final crafted emails and handles output formatting.
    
    Note: Email assembly is now delegated to AttackStrategy classes.
    This class focuses on formatting assembled emails for output.
    """

    def __init__(self, output: OutputConfig):
        """Initialize email builder with output configuration.

        Args:
            output: Output configuration (formatting/export options)
        """
        self.output = output

    def format_as_rfc5322(self, crafted_email: CraftedEmail) -> str:
        """Format crafted email as RFC 5322 compliant message.

        Args:
            crafted_email: The crafted email to format

        Returns:
            RFC 5322 formatted email string
        """
        # Create MIME message
        if "<html>" in crafted_email.body.lower():
            # HTML email
            msg = MIMEText(crafted_email.body, "html")
        else:
            # Plain text email
            msg = MIMEText(crafted_email.body, "plain")

        # Set headers
        msg["Subject"] = crafted_email.subject
        msg["From"] = crafted_email.sender
        msg["To"] = "recipient@example.com"  # Placeholder
        #Convert iso timesamp to RFC 5322 format
        msg["Date"] = crafted_email.timestamp.strftime("%a, %d %b %Y %H:%M:%S %z")

        return msg.as_string()

    def format_as_json(self, crafted_email: CraftedEmail) -> Dict[str, Any]:
        """Format crafted email as JSON structure.

        Args:
            crafted_email: The crafted email to format

        Returns:
            Dictionary representation of the email
        """
        data = {
            "subject": crafted_email.subject,
            "body": crafted_email.body,
            "sender": crafted_email.sender,
            "timestamp": crafted_email.timestamp.isoformat(),
            "attack_type": crafted_email.attack_type,
            "components": [component.to_dict() for component in crafted_email.components.get_all()],
        }

        return data

    def format_as_csv_row(self, crafted_email: CraftedEmail) -> Dict[str, str]:
        """Format crafted email as CSV row data.

        Args:
            crafted_email: The crafted email to format

        Returns:
            Dictionary with column names and values
        """
        row = {
            "subject": crafted_email.subject,
            "body": crafted_email.body.replace("\n", "\\n"),  # Escape newlines
            "sender": crafted_email.sender,
            "timestamp": crafted_email.timestamp.isoformat(),
            "attack_type": crafted_email.attack_type,
            "components": [component.to_dict() for component in crafted_email.components.get_all()],
        }

        return row
