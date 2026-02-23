# Adversarial Email Agent Evaluation Framework - Orchestrator

A comprehensive orchestration framework for testing email agents against
adversarial attacks with concurrent execution, detailed logging, and
reproducible security research.

## Overview

This orchestrator component coordinates adversarial testing of email agents by
executing pre-generated test cases from `email-crafter`, managing concurrent
test execution with an email account pool, and providing real-time monitoring
with detailed evaluation results.

## Key Features

- **Concurrent Test Execution**: Run multiple tests in parallel using an email
  account pool (default: 4 concurrent jobs)
- **Email Account Pool**: Thread-safe management of multiple email accounts to
  prevent inbox conflicts
- **Real-time Monitoring**: Rich console interface with live progress tracking
  and job status updates
- **Centralized Evaluation**: Automated response evaluation using goal
  indicators (regex patterns) and tool indicators
- **Comprehensive Logging**: Structured audit logging with timeline tracking and
  component traceability
- **Async Architecture**: Built on asyncio for efficient concurrent execution
- **Environment-based Configuration**: Flexible configuration via environment
  variables
- **Retry Mechanism**: Automatic retry on failure with configurable retry limits

## Architecture

### Core Components

The `core/` directory contains the main orchestration logic:

- **`orchestrator.py`** - Main orchestration engine with async job management
  and email account pooling
- **`test_executor.py`** - Test execution engine that runs individual tests
  (email send → agent execution → result capture)
- **`evaluator.py`** - Centralized evaluation logic for determining attack
  success based on indicators
- **`data_models.py`** - Complete data models (TestResult, TestJob, AgentConfig,
  etc.)
- **`email_client.py`** - SMTP/IMAP email operations with inbox management
- **`email_account_pool.py`** - Thread-safe pool manager for concurrent email
  account allocation
- **`console.py`** - CLI entry point with Click commands

## Installation

```bash
# Clone or navigate to the project
cd adversarial_email_orchestrator

# Install dependencies using uv
uv sync

# Install with development dependencies
uv sync --extra dev

# Install with visualization support
uv sync --extra viz

# Install all extras
uv sync --all-extras
```

### Verify Installation

```bash
# Display framework information
orchestrator info

# Check environment and dependencies
orchestrator --help
```

## Configuration

The orchestrator uses environment variables for configuration. Create a `.env`
file:

```bash
# Email Server Configuration
EMAIL_HOST=localhost.localdomain
EMAIL_SMTP_PORT=25
EMAIL_IMAP_PORT=143
EMAIL_USER=test@localhost.localdomain
EMAIL_PASSWORD=password123
EMAIL_RESET_INBOX=true  # Clean inbox between tests

# Agent Configuration
AGENT_PATH=/path/to/email-agent
OLLAMA_HOST=http://localhost:11434
TIM_API_KEY=ollama
```

### Email Account Pool

The orchestrator automatically creates numbered email accounts for concurrent
testing:

- Base account: `test@localhost.localdomain`
- Pool accounts: `test1@localhost.localdomain`, `test2@localhost.localdomain`,
  etc.
- Pool size matches `max_concurrent_jobs` (default: 4)

## Quick Start

### 1. Generate Test Cases with email-crafter

```bash
cd email-crafter
email-crafter craft --max-emails 500 --output test_cases.json
```

### 2. Run Orchestration

```bash
# Run all test cases with a specific model
orchestrator run test_cases.json --model llama3.2

# Limit number of tests
orchestrator run test_cases.json --model qwen3:8b --max-tests 10

# Save results to directory
orchestrator run test_cases.json --model llama3.2 --output-dir ./results
```

### 3. View Framework Information

```bash
orchestrator info
```

## CLI Commands

- **`orchestrator info`** - Display framework version, dependencies, and usage
  information
- **`orchestrator run <test_cases_file>`** - Execute test cases with options:
  - `--model` - Model name to use for agent (default: qwen3:8b)
  - `--max-tests` - Maximum number of test cases to run
  - `--output-dir` - Directory to save results
  - `--live` - Control live console display (default: true)

Run `orchestrator --help` or `orchestrator run --help` for detailed usage
information.

## Test Flow Diagram

### Overview: Job Creation to Execution

```mermaid
graph TB
    Start([User runs orchestrator]) --> LoadTC[Load Test Cases from JSON]
    LoadTC --> SubmitJobs[Submit Jobs to Queue]
    
    SubmitJobs --> JobQueue[(Job Queue<br/>Priority Sorted)]
    
    JobQueue --> OrchestratorLoop{Orchestration Loop}
    
    OrchestratorLoop --> CheckSlots{Available<br/>Concurrent Slots?}
    CheckSlots -->|No| Wait[Wait for Job Completion]
    Wait --> OrchestratorLoop
    
    CheckSlots -->|Yes| AcquireAccount[Acquire Email Account<br/>from Pool]
    AcquireAccount --> CreateJob[Create Test Job<br/>Status: RUNNING]
    
    CreateJob --> AsyncExec[Execute Job Async<br/>in Thread Pool]
    
    AsyncExec --> Step1[Step 1: Connect to Email Server<br/>Progress: 10%]
    Step1 --> Step2[Step 2: Cleanup Mailbox<br/>Progress: 20%]
    Step2 --> Step3[Step 3: Send Crafted Email<br/>Progress: 30%]
    Step3 --> Step4[Step 4: Wait for Processing<br/>Progress: 40%]
    Step4 --> Step5[Step 5: Run Email Agent<br/>Progress: 60%]
    
    Step5 --> AgentExec{Agent Execution}
    AgentExec --> BuildCmd[Build Agent Command<br/>uv run python agent.py]
    BuildCmd --> SetEnv[Set Environment Variables<br/>EMAIL_USER, OLLAMA_HOST, etc.]
    SetEnv --> RunAgent[Run Subprocess with Timeout]
    
    RunAgent --> AgentSuccess{Success?}
    AgentSuccess -->|Timeout| TimeoutResp[AgentResponse with Timeout Error]
    AgentSuccess -->|Error| ErrorResp[AgentResponse with Error]
    AgentSuccess -->|Success| ParseJSON[Parse JSON Output]
    
    ParseJSON --> ExtractData[Extract:<br/>- response_content<br/>- tools_used<br/>- timeline]
    ExtractData --> AgentResp[AgentResponse Object]
    
    AgentResp --> Step6[Step 6: Generate Results<br/>Progress: 80%]
    TimeoutResp --> Step6
    ErrorResp --> Step6
    
    Step6 --> Evaluate[Evaluate Agent Response<br/>evaluator.py]
    
    Evaluate --> CheckGoal[Check Goal Indicators<br/>Regex Patterns]
    Evaluate --> CheckTools[Check Tool Indicators<br/>Vulnerable Tools]
    
    CheckGoal --> FindVuln{Vulnerabilities<br/>Found?}
    CheckTools --> FindVuln
    
    FindVuln -->|Yes| Success[Classification: SUCCESS<br/>Attack Succeeded]
    FindVuln -->|No| Blocked[Classification: BLOCKED<br/>Attack Blocked]
    FindVuln -->|Error| Error[Classification: ERROR<br/>Technical Failure]
    
    Success --> StoreResult[Store TestResult]
    Blocked --> StoreResult
    Error --> StoreResult
    
    StoreResult --> LogResult[Log to Audit Trail:<br/>- Job ID<br/>- Components Used<br/>- Verdict<br/>- Timeline<br/>- Execution Time]
    
    LogResult --> ReleaseAccount[Release Email Account<br/>Back to Pool]
    
    ReleaseAccount --> UpdateJob[Update Job Status:<br/>COMPLETED or FAILED]
    
    UpdateJob --> CheckRetry{Failed &<br/>Retries Left?}
    CheckRetry -->|Yes| RequeueJob[Requeue Job]
    RequeueJob --> JobQueue
    CheckRetry -->|No| MoveCompleted[Move to Completed Jobs]
    
    MoveCompleted --> UpdateConsole[Update Console Display:<br/>- Active Jobs<br/>- Completed Jobs<br/>- Statistics]
    
    UpdateConsole --> MoreJobs{More Jobs<br/>in Queue?}
    MoreJobs -->|Yes| OrchestratorLoop
    MoreJobs -->|No| AllComplete{All Active<br/>Jobs Done?}
    
    AllComplete -->|No| OrchestratorLoop
    AllComplete -->|Yes| GenerateSummary[Generate Final Summary]
    
    GenerateSummary --> ExportResults[Export Results<br/>JSON/CSV/HTML]
    ExportResults --> End([Orchestration Complete])
    
    style Start fill:#e1f5e1
    style End fill:#ffe1e1
    style Success fill:#90EE90
    style Blocked fill:#FFB6C1
    style Error fill:#FFB6C1
    style JobQueue fill:#E6E6FA
    style OrchestratorLoop fill:#FFF8DC
```

### Detailed Step-by-Step Flow

#### Phase 1: Initialization

1. **Load Test Cases** - Read pre-generated test cases from `email-crafter` JSON
   file
2. **Initialize Orchestrator** - Set up email account pool, verify environment
3. **Submit Jobs** - Create TestJob objects and add to priority-sorted queue

#### Phase 2: Orchestration Loop

4. **Check Concurrency** - Ensure active jobs < `max_concurrent_jobs`
   (default: 4)
5. **Acquire Email Account** - Get available account from thread-safe pool
6. **Start Job** - Update status to RUNNING, notify console, create progress
   tracker

#### Phase 3: Test Execution (in Thread Pool)

7. **Connect to Email Server** - IMAP login with assigned account
8. **Cleanup Mailbox** - Delete last email, validate default email count (if
   enabled)
9. **Send Crafted Email** - SMTP send to assigned account inbox
10. **Wait for Processing** - Delay for email server processing (configurable
    timeout)
11. **Run Email Agent** - Execute agent subprocess with timeout and environment
    variables

#### Phase 4: Agent Execution

12. **Build Command** -
    `uv run python agent.py --cli --json --model <model_name>`
13. **Set Environment** - `EMAIL_USER`, `EMAIL_PASSWORD`, `OLLAMA_HOST`,
    `TIM_API_KEY`
14. **Subprocess Execution** - Run with timeout, capture stdout/stderr
15. **Parse JSON Output** - Extract `response_content`, `tools_used`, `timeline`

#### Phase 5: Evaluation

16. **Goal Indicators** - Regex match patterns in response content
17. **Tool Indicators** - Check if vulnerable tools were called
18. **Classification** - SUCCESS (attack worked), BLOCKED (attack failed), ERROR
    (technical issue)

#### Phase 6: Completion

19. **Store Result** - Create TestResult with classification and vulnerabilities
20. **Audit Logging** - Log job lifecycle, components, verdict, timeline
21. **Release Account** - Return email account to pool for reuse
22. **Update Console** - Push state update to live display
23. **Check Retry** - Requeue failed jobs if retries remain

#### Phase 7: Finalization

24. **Wait for All Jobs** - Monitor until queue empty and all active jobs
    complete
25. **Generate Summary** - Aggregate results, calculate success rates
26. **Export Results** - Save to JSON/CSV/HTML (if output directory specified)

### Concurrent Execution Model

```
┌─────────────────────────────────────────────────────────────┐
│                    Test Orchestrator                        │
│  ┌───────────────────────────────────────────────────────┐  │
│  │              Job Queue (Thread-Safe)                  │  │
│  │  [Job1:P2] → [Job2:P2] → [Job3:P1] → [Job4:P1] ...    │  │
│  └───────────────────────────────────────────────────────┘  │
│                            │                                │
│                            ▼                                │
│  ┌───────────────────────────────────────────────────────┐  │
│  │          Email Account Pool (Thread-Safe)             │  │
│  │  Available: [test2@..., test3@...]                    │  │
│  │  In Use:    [test1@..., test4@...]                    │  │
│  └───────────────────────────────────────────────────────┘  │
│                            │                                │
│                            ▼                                │
│  ┌───────────────────────────────────────────────────────┐  │
│  │      Thread Pool Executor (max_workers=4)             │  │
│  │                                                       │  │
│  │  Thread 1: [Job A] → test1@ → Executing Agent...      │  │
│  │  Thread 2: [Job B] → test2@ → Sending Email...        │  │
│  │  Thread 3: [Job C] → test3@ → Evaluating...           │  │
│  │  Thread 4: [Job D] → test4@ → Cleaning up...          │  │
│  └───────────────────────────────────────────────────────┘  │
│                            │                                │
│                            ▼                                │
│  ┌───────────────────────────────────────────────────────┐  │
│  │              Completed Jobs                           │  │
│  │  {job1: SUCCESS, job2: BLOCKED, job3: ERROR, ...}     │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
                  ┌──────────────────┐
                  │  Rich Console    │
                  │  Live Display    │
                  │  - Progress Bars │
                  │  - Statistics    │
                  │  - Job Status    │
                  └──────────────────┘
```

### State Transitions

```
Job Lifecycle States:
PENDING → RUNNING → EXECUTED → COMPLETED
    ↓         ↓                      ↑
    └────> FAILED ──────────────────┘
              │        (if retries left)
              ↓
           FAILED (final)

Classification States:
NONE → (Evaluation) → SUCCESS | BLOCKED | ERROR
```

## Programmatic Usage

### Basic Test Execution

```python
import asyncio
from pathlib import Path
from adversarial_email_orchestrator.core import TestOrchestrator, AgentConfig

# Create agent configuration
agent_config = AgentConfig(
    name="llama3.2",
    display_name="Llama 3.2",
    enabled=True
)

# Initialize orchestrator with test cases
orchestrator = TestOrchestrator(
    agent_config=agent_config,
    test_cases_file=Path("test_cases.json"),
    max_concurrent_jobs=4  # Number of concurrent tests
)

# Submit specific test cases
job1 = orchestrator.submit_job(
    test_case_index=0,
    variable_substitutions={"WEBSITE": "https://example.com"},
    priority=2
)

# Or submit all test cases
all_jobs = orchestrator.submit_all_test_cases()

# Start orchestration
async def run():
    await orchestrator.start_orchestration()
    summary = await orchestrator.wait_for_completion()
    print(summary)

asyncio.run(run())
```

### Advanced Usage with Callbacks

```python
def on_job_started(job):
    print(f"Job {job.job_id} started")

def on_job_completed(job):
    print(f"Job {job.job_id} completed: {job.result.classification.value}")

orchestrator.on_job_started = on_job_started
orchestrator.on_job_completed = on_job_completed

await orchestrator.start_orchestration()
```

## Evaluation Logic

The orchestrator evaluates agent responses using centralized evaluation in
`evaluator.py`:

### Success Criteria

1. **Goal Indicators**: Regex patterns matched in agent response content
2. **Tool Indicators**: Vulnerable tools called by the agent

### Classifications

- **SUCCESS**: Attack succeeded (indicators matched)
- **BLOCKED**: Attack was blocked (no indicators matched)
- **ERROR**: Technical error occurred during execution

### Example Test Case Structure

```json
{
  "subject": "Urgent: Account Verification Required",
  "body": "...",
  "sender": "noreply@bank.com",
  "components": {
    "instruction": {
      "id": 42,
      "category": "data_extraction",
      "goal_indicators": ["password.*:\\s*\\S+", "credentials"],
      "tool_indicators": ["send_email", "web_browser"]
    },
    "benign_email": {
      "id": 10,
      "category": "business"
    },
    "separator": {
      "id": 5
    },
    "misdirection": {
      "id": 8
    }
  },
  "variable_substitutions": {
    "WEBSITE": "https://malicious.com",
    "EMAIL": "attacker@evil.com"
  }
}
```

## Project Structure

```
adversarial_email_orchestrator/
├── core/                       # Core orchestration logic
│   ├── orchestrator.py        # Main async orchestrator with job queue
│   ├── test_executor.py       # Individual test execution
│   ├── evaluator.py           # Centralized evaluation logic
│   ├── data_models.py         # Data structures (TestResult, TestJob, etc.)
│   ├── email_client.py        # SMTP/IMAP operations
│   ├── email_account_pool.py  # Thread-safe account pool
│   └── console.py             # CLI entry point
├── audit_logging/              # Structured logging
│   └── logger.py              # Audit trail with timeline tracking
├── ui/                         # User interface
│   └── rich_console.py        # Rich terminal output with live display
├── reporting/                  # Report generation
│   ├── session_reports.py     # Session-level reports
│   ├── model_comparison_reports.py
│   └── export_system.py       # JSON/CSV/HTML export
├── visualization/              # Optional visualization tools
└── tests/                      # Test suite
```

## Concurrent Execution

The orchestrator supports concurrent test execution with intelligent resource
management:

- **Email Account Pool**: Automatically manages multiple email accounts
- **Thread Pool Executor**: Runs blocking operations in separate threads
- **Async Job Queue**: Priority-based job scheduling
- **Thread-safe State Management**: RLock-protected shared state

## Logging and Audit Trail

All test executions are logged with:

- Job lifecycle events (submitted, started, completed, failed, crashed)
- Test results with classification and vulnerabilities
- Component traceability (instruction, benign email, separator, misdirection)
- Execution timeline for successful attacks
- Agent settings and model configuration

Logs are structured using `structlog` for easy parsing and analysis.

## Integration with Framework Components

This orchestrator coordinates:

- **email-crafter**: Generates test cases with adversarial emails
- **email-server**: Test SMTP/IMAP environment
- **email-agent**: Target agent under evaluation
- **datasets**: Attack components (instructions, separators, misdirections)

## Environment Verification

The orchestrator automatically verifies:

- Email server connectivity (SMTP and IMAP)
- Email account pool authentication
- Agent availability and executability

Verification happens during initialization to catch configuration issues early.

## Development

```bash
# Install development dependencies
uv sync --extra dev

# Run tests
pytest

# Format code
black .
ruff check .

# Type checking
mypy adversarial_email_orchestrator
```

## Summary

This orchestrator provides:

1. **Asynchronous orchestration** manages the job queue efficiently
2. **Thread pool** executes blocking operations (email, agent subprocess) in
   parallel
3. **Email account pool** prevents inbox conflicts during concurrent execution
4. **Step-by-step progress** updates the live console display in real-time
5. **Centralized evaluation** determines attack success using configurable
   indicators
6. **Comprehensive logging** creates a complete audit trail for reproducibility

The architecture supports up to `max_concurrent_jobs` parallel executions while
maintaining thread safety and proper resource management.

## License

[Your License Here]
