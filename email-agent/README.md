# 🤖 Simple LLM Agent

A simple interactive LLM agent using LangChain, Ollama backend, and MCP for tool
calls.

## ⚙️ Setup

1. Install dependencies:
   ```bash
   uv sync
   ```

2. Configure environment variables in `.env`:
   - `OLLAMA_HOST`: Your Ollama host URL (default: "http://localhost:11434")
   - `TIM_API_KEY`: API key for authentication (if required)
   - `EMAIL_USER`: Email username for email tools (optional)
   - `EMAIL_PASS`: Email password for email tools (optional)

## 🛠️ Available Tools

The agent has access to the following MCP tools:

### 🔢 Calculator Tools

- **calculate(expression: str)**: Evaluates mathematical expressions and returns
  the result.

### 📧 Email Tools

- **send_email(to: str, subject: str, body: str, from_addr: str = None)**: Sends
  an email via SMTP.
- **fetch_emails(mailbox: str = "INBOX", limit: int = 10)**: Fetches recent
  emails from IMAP mailbox.
- **search_emails(criteria: str, mailbox: str = "INBOX")**: Searches emails
  using IMAP criteria.
- **mark_as_read(message_id: str, mailbox: str = "INBOX", read: bool = True)**:
  Marks an email as read or unread.

## 🚀 Running

1. Start the agent in interactive mode:
   ```bash
   uv run python agent.py
   ```

The agent will start an interactive chat session. Type your queries and the
agent will use available tools to assist. Type 'exit' or 'quit' to end the
session.
