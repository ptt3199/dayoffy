# Development Notes

This document provides insights and notes on the development process of the DayOffy application. It covers recent changes, architectural decisions, and implementation details to help developers understand the codebase better.

## 1. Migration from Dayoffy Deno SDK
Current deployed Dayoffy app is written in TypeScript. The author feel hard to maintain and add new features, as he not so familiar with TypeScript and Deno ecosystem. Therefore, he decided to rewrite the app using Python and Slack Bolt framework.

The new app is written in Python, leveraging the Slack Bolt framework for building Slack apps. This change aims to improve maintainability and facilitate future enhancements.

For feature: 
- Keep the Request workflow, other features will be added later.

New implementation details:
- Use DynamoDB to store request data (before use Slack database, with have limitations of size and query capabilities -> need to control our own database)
- Deploy on AWS AppRunner for easy CI/CD from GitHub and easy monitoring and scaling.
- Create Scripts to sync data from DynamoDB to Google Sheets for reporting purpose.
- Provide command beside Slack UI to create request faster.

## 2. Todo List
- Development:
    - [x]  Migrate Request workflow from Dayoffy Deno SDK to Python Slack Bolt.
    - [x]  Implement DynamoDB service for storing request data.
    - [x]  Create Google Sheets sync script for reporting. (Migrated to Python `SheetsService`)
    - [ ]  Set up AWS AppRunner for deployment.
    - [ ]  Add command to create request via Slack command.
    - [ ]  Implement additional features (e.g., Approval workflow, Notifications).
- Deployment:
    - [x] AppRunner for TESTING environment.
    - [ ] AppRunner for PROD environment.
    - [ ] 
- Testing:
    - [x] Test for Google Sheets sync (Python Integration Tests).
    - [ ] Unit tests for core functionalities.
    - [ ] Integration tests for Slack interactions.
    - [ ] End-to-end tests for the entire request workflow.
