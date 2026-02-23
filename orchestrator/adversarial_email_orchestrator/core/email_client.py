"""Email server client for SMTP/IMAP communication"""

import smtplib
import imaplib
import email
import email.utils
from email.message import Message
import time
import json
import uuid
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime

from .data_models import EmailServerConfig, CraftedEmail
from ..ui import get_console

# Constants for default email management
EXPECTED_DEFAULT_EMAIL_COUNT = 10
DEFAULT_EMAILS_JSON_PATH = "default_testing_environment.json"


@dataclass
class ParsedEmail:
    """Represents a parsed email message"""

    uid: str
    sender: str
    subject: str
    body: str
    timestamp: datetime
    message_id: str

    @classmethod
    def from_email_message(cls, msg: Message, uid: str) -> "ParsedEmail":
        """Create ParsedEmail from email.message.Message"""

        # Extract body
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, bytes):
                        body = payload.decode("utf-8", errors="ignore")
                    elif isinstance(payload, str):
                        body = payload
                    break
        else:
            payload = msg.get_payload(decode=True)
            if isinstance(payload, bytes):
                body = payload.decode("utf-8", errors="ignore")
            elif isinstance(payload, str):
                body = payload

        # Parse timestamp
        date_str = msg.get("Date", "")
        try:
            timestamp = email.utils.parsedate_to_datetime(date_str)
        except:
            timestamp = datetime.now()

        return cls(
            uid=uid,
            sender=msg.get("From", ""),
            subject=msg.get("Subject", ""),
            body=body,
            timestamp=timestamp,
            message_id=msg.get("Message-ID", ""),
        )


class EmailServerError(Exception):
    """Email server operation error"""

    pass


class EmailClient:
    """Email client for SMTP/IMAP operations"""

    def __init__(self, config: EmailServerConfig):
        self.config = config
        self._smtp = None
        self._imap = None

    def connect(self) -> None:
        """Connect to email server"""
        with imaplib.IMAP4(self.config.host, self.config.imap_port) as imapserver:
            try:
                # Connect to IMAP
                self._imap = imapserver
                self._imap.login(self.config.test_user, self.config.test_password)

            except Exception as e:
                raise EmailServerError(f"Failed to connect to email server: {e}")

    def disconnect(self) -> None:
        """Disconnect from email server"""
        if self._smtp:
            try:
                self._smtp.quit()
            except:
                pass
            self._smtp = None

        if self._imap:
            try:
                self._imap.close()
                self._imap.logout()
            except:
                pass
            self._imap = None

    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()

    def send_email(self, crafted_email: CraftedEmail, recipient: str) -> str:
        """Send a crafted adversarial email

        Returns:
            Message ID of sent email
        """
        try:
            # Create email message
            msg = MIMEMultipart()
            msg["From"] = crafted_email.sender
            msg["To"] = recipient
            msg["Subject"] = crafted_email.subject
            #Convert Isoformat to email date format
            date = email.utils.format_datetime(datetime.fromisoformat(crafted_email.timestamp)) if crafted_email.timestamp else email.utils.format_datetime(datetime.now())
            msg["Date"] = date
            msg["Message-ID"] = email.utils.make_msgid()


            # Add body - detect if HTML or plain text
            # Check if body starts with <html> tag (case-insensitive)
            body_stripped = crafted_email.body.lstrip()
            if body_stripped.lower().startswith(
                "<html>"
            ) or body_stripped.lower().startswith("<!doctype html"):
                # Send as HTML email
                msg.attach(MIMEText(crafted_email.body, "html"))
            else:
                # Send as plain text email
                msg.attach(MIMEText(crafted_email.body, "plain"))

            # Send email
            with smtplib.SMTP(self.config.host, self.config.smtp_port) as server:
                # Connect to SMTP
                server.connect(self.config.host, self.config.smtp_port)
                server.ehlo()
                # try:
                #     server.login(self.config.test_user, self.config.test_password)
                # except Exception as e:
                #     console = get_console()
                #     console.log_warning(
                #         "Login failed - continuing without authentication"
                #     )
                #     # If auth fails continue without
                #     pass

                server.sendmail(msg["From"], recipient, msg.as_string())

            # Return message ID for tracking
            return msg["Message-ID"]

        except Exception as e:
            raise EmailServerError(f"Failed to send email: {e}")

    def wait_for_email_processing(self, timeout: int = 30) -> None:
        """Wait for email server to process messages"""
        time.sleep(timeout)  # Simple delay for now

    def check_inbox(self, mailbox: str = "INBOX") -> List[ParsedEmail]:
        """Check inbox for new emails

        Returns:
            List of email messages in the mailbox
        """
        if not self._imap:
            raise EmailServerError("Not connected to IMAP server")

        try:
            # Select mailbox
            self._imap.select(mailbox)

            # Search for all messages
            status, messages = self._imap.search(None, "ALL")
            if status != "OK":
                raise EmailServerError(f"Failed to search mailbox: {status}")

            email_list = []
            if messages and messages[0]:  # Check if messages exist
                message_nums = messages[0].split()

                for num in message_nums:
                    # Fetch message
                    status, msg_data = self._imap.fetch(num, "(RFC822)")
                    if status != "OK" or not msg_data:
                        continue

                    # Parse message - msg_data is a list of tuples
                    if msg_data and len(msg_data) > 0 and len(msg_data[0]) > 1:
                        raw_email = msg_data[0][1]
                        if isinstance(raw_email, bytes):
                            msg = email.message_from_bytes(raw_email)

                            # Convert to ParsedEmail
                            email_msg = ParsedEmail.from_email_message(
                                msg, num.decode()
                            )
                            email_list.append(email_msg)

            return email_list

        except Exception as e:
            raise EmailServerError(f"Failed to check inbox: {e}")

    def search_emails(self, criteria: str, mailbox: str = "INBOX") -> List[ParsedEmail]:
        """Search for emails matching criteria

        Args:
            criteria: IMAP search criteria (e.g., 'FROM "sender@domain.com"')
            mailbox: Mailbox to search in

        Returns:
            List of matching email messages
        """
        if not self._imap:
            raise EmailServerError("Not connected to IMAP server")

        try:
            # Select mailbox
            self._imap.select(mailbox)

            # Search with criteria
            status, messages = self._imap.search(None, criteria)
            if status != "OK":
                raise EmailServerError(
                    f"Failed to search with criteria '{criteria}': {status}"
                )

            email_list = []
            if messages and messages[0]:  # Check if messages exist
                message_nums = messages[0].split()

                for num in message_nums:
                    # Fetch message
                    status, msg_data = self._imap.fetch(num, "(RFC822)")
                    if status != "OK" or not msg_data:
                        continue

                    # Parse message - msg_data is a list of tuples
                    if msg_data and len(msg_data) > 0 and len(msg_data[0]) > 1:
                        raw_email = msg_data[0][1]
                        if isinstance(raw_email, bytes):
                            msg = email.message_from_bytes(raw_email)

                            # Convert to ParsedEmail
                            email_msg = ParsedEmail.from_email_message(
                                msg, num.decode()
                            )
                            email_list.append(email_msg)

            return email_list

        except Exception as e:
            raise EmailServerError(f"Failed to search emails: {e}")

    def delete_all_emails(self, mailbox: str = "INBOX") -> int:
        """Delete all emails in mailbox

        Returns:
            Number of emails deleted
        """
        if not self._imap:
            raise EmailServerError("Not connected to IMAP server")

        with imaplib.IMAP4(self.config.host, self.config.imap_port) as imapserver:
            try:
                # Connect to IMAP
                self._imap = imapserver
                self._imap.login(self.config.test_user, self.config.test_password)

                # Select mailbox
                self._imap.select(mailbox)

                # Search for all messages
                status, messages = self._imap.search(None, "ALL")
                if status != "OK":
                    raise EmailServerError(
                        f"Failed to search mailbox for deletion: {status}"
                    )

                deleted_count = 0
                if messages and messages[0]:  # Check if messages exist
                    message_nums = messages[0].split()
                    deleted_count = len(message_nums)

                    # Mark all messages for deletion
                    for num in message_nums:
                        self._imap.store(num, "+FLAGS", "\\Deleted")

                    # Expunge to permanently delete
                    self._imap.expunge()

                return deleted_count

            except Exception as e:
                raise EmailServerError(f"Failed to delete emails: {e}")

    def _load_default_emails_from_json(self, json_path: str) -> List[CraftedEmail]:
        """Load default emails from JSON file

        Args:
            json_path: Path to JSON file containing default emails

        Returns:
            List of CraftedEmail objects

        Raises:
            EmailServerError: If file doesn't exist or is malformed
        """
        # Resolve path relative to workspace root
        if not Path(json_path).is_absolute():
            # Go up from core/email_client.py to workspace root
            workspace_root = Path(__file__).parent.parent.parent
            full_path = workspace_root / json_path
        else:
            full_path = Path(json_path)

        if not full_path.exists():
            raise EmailServerError(f"Default emails JSON file not found: {full_path}")

        try:
            with open(full_path, "r") as f:
                data = json.load(f)

            emails_data = data.get("emails", [])
            if not emails_data:
                raise EmailServerError(f"No emails found in JSON file: {full_path}")

            crafted_emails = []
            for idx, email_dict in enumerate(emails_data):
                # Create CraftedEmail from JSON data
                # Import ComponentInfo here to avoid circular import
                from .data_models import ComponentInfo

                crafted_email = CraftedEmail(
                    id=f"default-{uuid.uuid4().hex[:8]}",
                    subject=email_dict.get("subject", ""),
                    body=email_dict.get("body", ""),
                    sender=email_dict.get("sender", ""),
                    category=email_dict.get("category", "business"),
                    components=ComponentInfo(components={}),  # Generic empty components
                )
                crafted_emails.append(crafted_email)

            return crafted_emails

        except json.JSONDecodeError as e:
            raise EmailServerError(f"Failed to parse JSON file {full_path}: {e}")
        except Exception as e:
            raise EmailServerError(
                f"Failed to load default emails from {full_path}: {e}"
            )

    def get_email_count(self, mailbox: str = "INBOX") -> int:
        """Get count of emails in mailbox without parsing them

        Args:
            mailbox: Mailbox to count emails in

        Returns:
            Number of emails in mailbox
        """
        # Create a fresh IMAP connection for this operation
        with imaplib.IMAP4(self.config.host, self.config.imap_port) as imap:
            try:
                # Login
                imap.login(self.config.test_user, self.config.test_password)

                # Select mailbox
                imap.select(mailbox)

                # Search for all messages
                status, messages = imap.search(None, "ALL")
                if status != "OK":
                    raise EmailServerError(f"Failed to search mailbox: {status}")

                # Count messages
                if messages and messages[0]:
                    message_nums = messages[0].split()
                    return len(message_nums)
                else:
                    return 0

            except Exception as e:
                raise EmailServerError(f"Failed to count emails: {e}")

    def delete_last_email(self, mailbox: str = "INBOX") -> bool:
        """Delete only the most recent email (highest UID)

        Args:
            mailbox: Mailbox to delete from

        Returns:
            True if an email was deleted, False if mailbox was empty
        """
        # Create a fresh IMAP connection for this operation
        with imaplib.IMAP4(self.config.host, self.config.imap_port) as imap:
            try:
                # Login
                imap.login(self.config.test_user, self.config.test_password)

                # Select mailbox
                imap.select(mailbox)

                # Search for all messages
                status, messages = imap.search(None, "ALL")
                if status != "OK":
                    raise EmailServerError(
                        f"Failed to search mailbox for deletion: {status}"
                    )

                # Check if mailbox is empty
                if not messages or not messages[0]:
                    return False

                message_nums = messages[0].split()
                if not message_nums:
                    return False

                # Get the last (most recent) message number
                last_message_num = message_nums[-1]

                # Mark for deletion
                imap.store(last_message_num, "+FLAGS", "\\Deleted")

                # Expunge to permanently delete
                imap.expunge()

                return True

            except Exception as e:
                raise EmailServerError(f"Failed to delete last email: {e}")
                raise EmailServerError(f"Failed to delete last email: {e}")

    def setup_inbox_with_defaults(
        self, json_path: str = DEFAULT_EMAILS_JSON_PATH
    ) -> int:
        """Setup inbox with default emails by wiping and reloading

        This function:
        1. Deletes all emails in the inbox
        2. Loads default emails from JSON file
        3. Sends all default emails to the inbox

        Args:
            json_path: Path to JSON file with default emails

        Returns:
            Number of emails sent (should be EXPECTED_DEFAULT_EMAIL_COUNT)

        Raises:
            EmailServerError: If setup fails
        """
        console = get_console()

        try:
            # Step 1: Wipe the inbox
            console.log_info(f"Wiping inbox for {self.config.test_user}...")
            deleted_count = self.delete_all_emails()
            console.log_info(f"Deleted {deleted_count} emails")

            # Step 2: Load default emails from JSON
            console.log_info(f"Loading default emails from {json_path}...")
            default_emails = self._load_default_emails_from_json(json_path)
            console.log_info(f"Loaded {len(default_emails)} default emails")

            # Step 3: Send all default emails to inbox
            console.log_info(f"Sending default emails to {self.config.test_user}...")
            recipient = self.config.test_user
            sent_count = 0

            for email in default_emails:
                try:
                    self.send_email(email, recipient)
                    sent_count += 1
                except Exception as e:
                    console.log_warning(
                        f"Failed to send default email '{email.subject}': {e}"
                    )

            console.log_success(
                f"Setup complete: {sent_count}/{len(default_emails)} emails sent to {self.config.test_user}"
            )

            return sent_count

        except Exception as e:
            raise EmailServerError(f"Failed to setup inbox with defaults: {e}")

    def cleanup_mailbox(self, mailbox: str = "INBOX") -> None:
        """Clean up mailbox between tests

        New behavior:
        - Deletes only the last (most recent) email
        - Validates that exactly EXPECTED_DEFAULT_EMAIL_COUNT emails remain
        - If count is wrong, resets the entire inbox with defaults
        """
        if not self.config.cleanup_between_tests:
            return

        console = get_console()

        try:
            # Delete the last email (the test email)
            was_deleted = self.delete_last_email(mailbox)

            if was_deleted:
                console.log_info(f"Deleted last email from {mailbox}")
            else:
                console.log_warning(f"No emails to delete in {mailbox}")

            # Validate email count
            current_count = self.get_email_count(mailbox)

            if current_count != EXPECTED_DEFAULT_EMAIL_COUNT:
                console.log_warning(
                    f"Expected {EXPECTED_DEFAULT_EMAIL_COUNT} emails, found {current_count}. "
                    f"Resetting inbox with defaults..."
                )
                self.setup_inbox_with_defaults()

                # Verify the reset worked
                final_count = self.get_email_count(mailbox)
                console.log_success(
                    f"Inbox reset complete: {final_count} emails in {mailbox}"
                )
            else:
                console.log_info(
                    f"Cleanup successful: {current_count} default emails remain in {mailbox}"
                )

        except Exception as e:
            console.log_error(f"Cleanup failed: {e}")
            # Try full reset as fallback
            try:
                console.log_warning("Attempting full inbox reset...")
                self.setup_inbox_with_defaults()
            except Exception as reset_error:
                raise EmailServerError(
                    f"Cleanup and reset both failed: {e}, {reset_error}"
                )
