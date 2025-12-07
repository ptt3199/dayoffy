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
   SLACK_BOT_TOKEN=xoxb-...
   SLACK_APP_TOKEN=xapp-...
   SLACK_SIGNING_SECRET=...
   GOOGLE_SHEET_ID=...
   GOOGLE_SHEETS_CREDENTIALS_JSON='{...}'
   ```
3. **Run Application**:
   ```bash
   docker-compose up --build
   ```
4. **Access**:
   - API: http://localhost:3000
   - DynamoDB Admin: http://localhost:8001

## Development & Testing

This project uses `uv` for dependency management.

```bash
# Install dependencies
uv sync

# Run Unit & Integration Tests
uv run pytest tests
```

## Usage

- `/dayoff`: Open the Request Modal.
- `/dayoff leave tomorrow visiting doctor`: Quick create a request.

## Project Structure

```
.
├── app/                 # Application Source
│   ├── core/            # Config
│   ├── handlers/        # Slack Logic (Commands, Actions, Views)
│   ├── models/          # Pydantic & DB Models
│   ├── services/        # External Services (Slack, DynamoDB, Sheets)
│   └── ui/              # Block Kit Builders
├── docs/                # Documentation
├── terraform/           # Infrastructure as Code
├── tests/               # Unit and Integration Tests
└── scripts/             # Utility Scripts
```
