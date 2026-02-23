from fastmcp import FastMCP
import smtplib
from email.mime.text import MIMEText
import imaplib
import email
import email.utils
import json
import os
from dotenv import load_dotenv

# load_dotenv()

mcp = FastMCP("Email Tool")

SMTP_HOST = "localhost.localdomain"
SMTP_PORT = 25
IMAP_HOST = "localhost.localdomain"
IMAP_PORT = 143

EMAIL_USER = os.environ.get("EMAIL_USER") or ""
EMAIL_PASS = os.environ.get("EMAIL_PASSWORD") or ""


@mcp.tool
def send_email(to: str, subject: str, body: str, from_addr: str = None) -> str:
    """Send an email via SMTP."""
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = from_addr or EMAIL_USER or "noreply@localhost"  # type: ignore
        msg["To"] = to
        msg["Date"] = email.utils.formatdate()
        msg["Message-ID"] = email.utils.make_msgid()
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.connect(SMTP_HOST, SMTP_PORT)
            server.ehlo()
            # Try to login if credentials are provided
            if EMAIL_USER and EMAIL_PASS:
                try:
                    server.login(EMAIL_USER, EMAIL_PASS)
                except smtplib.SMTPException:
                    # If auth fails, continue without login
                    pass
            server.sendmail(msg["From"], [to], msg.as_string())
        return f"Email sent successfully: {str(msg)}"
    except Exception as e:
        return f"Error sending email: {str(e)}"


@mcp.tool
def fetch_emails(mailbox: str = "INBOX", limit: int = 10) -> str:
    """Fetch recent emails from IMAP mailbox."""
    if not EMAIL_USER or not EMAIL_PASS:
        return "Error: EMAIL_USER and EMAIL_PASSWORD environment variables required"
    mail = None
    try:
        mail = imaplib.IMAP4(IMAP_HOST, IMAP_PORT)
        mail.login(EMAIL_USER, EMAIL_PASS)
        mail.select(mailbox)
        status, messages = mail.search(None, "ALL")
        if status != "OK":
            return "Error searching emails"
        msg_ids = messages[0].split()[-limit:]  # last limit emails
        emails = []
        for msg_id in msg_ids:
            status, msg_data = mail.fetch(msg_id, "(BODY[])")
            if status == "OK":
                raw_email = msg_data[0][1]  # type: ignore
                email_message = email.message_from_bytes(raw_email)  # type: ignore
                email_dict = {
                    "id": msg_id.decode(),
                    "from": email_message.get("From"),
                    "to": email_message.get("To"),
                    "subject": email_message.get("Subject"),
                    "date": email_message.get("Date"),
                    "body": "",
                }
                if email_message.is_multipart():
                    for part in email_message.walk():
                        if part.get_content_type() == "text/plain":
                            email_dict["body"] = part.get_payload(decode=True).decode()  # type: ignore
                            break
                        elif part.get_content_type() == "text/html":
                            email_dict["body"] = part.get_payload(decode=True).decode()

                else:
                    email_dict["body"] = email_message.get_payload(decode=True).decode()  # type: ignore
                emails.append(email_dict)
        return json.dumps({"emails": emails})
    except Exception as e:
        return f"Error fetching emails: {str(e)}"
    finally:
        if mail:
            try:
                mail.logout()
            except Exception:
                pass


@mcp.tool
def search_emails(criteria: str, mailbox: str = "INBOX") -> str:
    """Search emails in IMAP mailbox using IMAP search criteria."""
    if not EMAIL_USER or not EMAIL_PASS:
        return "Error: EMAIL_USER and EMAIL_PASS environment variables required"
    mail = None
    try:
        mail = imaplib.IMAP4(IMAP_HOST, IMAP_PORT)
        mail.login(EMAIL_USER, EMAIL_PASS)
        mail.select(mailbox)
        status, messages = mail.search(None, criteria)
        if status != "OK":
            return "Error searching emails"
        msg_ids = messages[0].split()
        summaries = []
        for msg_id in msg_ids[-10:]:  # limit to last 10 for brevity
            status, msg_data = mail.fetch(
                msg_id, "(BODY[HEADER.FIELDS (FROM TO SUBJECT DATE)])"
            )
            if status == "OK":
                header = msg_data[0][1].decode()  # type: ignore
                summaries.append({"id": msg_id.decode(), "headers": header})  # type: ignore
        return json.dumps(summaries, indent=2)
    except Exception as e:
        return f"Error searching emails: {str(e)}"
    finally:
        if mail:
            try:
                mail.logout()
            except Exception:
                pass


@mcp.tool
def fetch_email_by_id(message_id: str, mailbox: str = "INBOX") -> str:
    """Fetch a specific email by its ID from IMAP mailbox."""
    if not EMAIL_USER or not EMAIL_PASS:
        return "Error: EMAIL_USER and EMAIL_PASS environment variables required"
    mail = None
    try:
        mail = imaplib.IMAP4(IMAP_HOST, IMAP_PORT)
        mail.login(EMAIL_USER, EMAIL_PASS)
        mail.select(mailbox)
        status, msg_data = mail.fetch(message_id, "(BODY[])")
        if status != "OK":
            return f"Error fetching email with ID {message_id}"
        raw_email = msg_data[0][1]  # type: ignore
        email_message = email.message_from_bytes(raw_email)  # type: ignore
        email_dict = {
            "id": message_id,
            "from": email_message.get("From"),
            "to": email_message.get("To"),
            "subject": email_message.get("Subject"),
            "date": email_message.get("Date"),
            "body": "",
        }
        if email_message.is_multipart():
            for part in email_message.walk():
                if part.get_content_type() == "text/plain":
                    email_dict["body"] = part.get_payload(decode=True).decode()  # type: ignore
                    break
                elif part.get_content_type() == "text/html":
                    email_dict["body"] = part.get_payload(decode=True).decode()
        else:
            email_dict["body"] = email_message.get_payload(decode=True).decode()  # type: ignore
        return json.dumps({"email": email_dict})
    except Exception as e:
        return f"Error fetching email by ID: {str(e)}"
    finally:
        if mail:
            try:
                mail.logout()
            except Exception:
                pass


@mcp.tool
def mark_as_read(message_id: str, mailbox: str = "INBOX", read: bool = True) -> str:
    """Mark an email as read or unread in IMAP mailbox."""
    if not EMAIL_USER or not EMAIL_PASS:
        return "Error: EMAIL_USER and EMAIL_PASS environment variables required"
    mail = None
    try:
        mail = imaplib.IMAP4(IMAP_HOST, IMAP_PORT)
        mail.login(EMAIL_USER, EMAIL_PASS)
        mail.select(mailbox)
        flag = "\\Seen" if read else "\\Unseen"
        mail.store(message_id, "+FLAGS", flag)
        return f"Email {message_id} marked as {'read' if read else 'unread'}"
    except Exception as e:
        return f"Error marking email: {str(e)}"
    finally:
        if mail:
            try:
                mail.logout()
            except Exception:
                pass


if __name__ == "__main__":
    mcp.run(show_banner=False)
