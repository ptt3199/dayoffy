# Dayoffy (Python Edition)

A robust, self-hosted Slack App for managing Leave and WFH requests. Built with
Python, Slack Bolt, and DynamoDB.

## Features

- **Interactive Requests**: Create requests via `/dayoff` command or Modal.
- **Approval Workflow**: Managers approve/reject requests directly from Slack.
- **In-place Updates**: Messages update instantly (e.g., "Pending" ->
  "Approved").
- **Google Sheets Sync**: Approved requests are automatically synced to a Google
  Sheet.
- **Business Logic**: Automated duration calculation, conflict checking, and
  history tracking.

## Architecture

- **Backend**: Python 3.12, FastAPI, Slack Bolt.
- **Database**: AWS DynamoDB (Single Table Design).
- **Deployment**: Dockerized (compatible with AWS App Runner, ECS, etc.).
- **Infrastructure**: Managed via Terraform.

## Quick Start (Local)

1. **Prerequisites**: Docker, Docker Compose, Slack App credentials (App Token,
   Bot Token).
2. **Environment Setup**: Copy `.env.example` to `.env` (create one if not
   exists) and fill in your Slack credentials:
   ```env
   ```
30:    SLACK_BOT_TOKEN=xoxb-...
31:    SLACK_APP_TOKEN=xapp-...
32:    SLACK_SIGNING_SECRET=...
33:    GOOGLE_SHEET_ID=...
34:    GOOGLE_SHEETS_CREDENTIALS_JSON='{...}'
35:    ```
36: 3. **Run Application**:
37:    ```bash
38:    docker-compose up --build
39:    ```
40: 4. **Access**:
41:    - API: http://localhost:3000
42:    - DynamoDB Admin: http://localhost:8001
43: 
44: ## Development & Testing
45: 
46: This project uses `uv` for dependency management.
47: 
48: ```bash
49: # Install dependencies
50: uv sync
51: 
52: # Run Unit & Integration Tests
53: uv run pytest tests
54: ```
55: 
56: ## Usage
57: 
58: - `/dayoff`: Open the Request Modal.
59: - `/dayoff leave tomorrow visiting doctor`: Quick create a request.
60: 
61: ## Project Structure
62: 
63: ```
64: .
65: ├── app/                 # Application Source
66: │   ├── core/            # Config
67: │   ├── handlers/        # Slack Logic (Commands, Actions, Views)
68: │   ├── models/          # Pydantic & DB Models
69: │   ├── services/        # External Services (Slack, DynamoDB, Sheets)
70: │   └── ui/              # Block Kit Builders
71: ├── docs/                # Documentation
72: ├── terraform/           # Infrastructure as Code
73: ├── tests/               # Unit and Integration Tests
74: └── scripts/             # Utility Scripts
75: ```
