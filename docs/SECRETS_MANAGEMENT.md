# Secrets Management Guide

This guide provides the necessary commands to update the application secrets in AWS Secrets Manager.
Terraform calculates the initial secrets with placeholder values. You **MUST** update these with real values for the application to function.

## 1. Prerequisites

- **AWS CLI** installed and configured.
- Appropriate permissions to update secrets.

## 2. Secrets Structure

The application expects the following keys in the secret JSON:

```json
{
  "SLACK_BOT_TOKEN": "xoxb-...",
  "SLACK_APP_TOKEN": "xapp-...",
  "SLACK_SIGNING_SECRET": "...",
  "GAS_WEB_APP_URL": "(REMOVED - No longer used)",
  "GAS_SECRET": "(REMOVED - No longer used)",
  "GOOGLE_SHEET_ID": "1abc...",
  "GOOGLE_SHEETS_CREDENTIALS_JSON": "{\"type\": \"service_account\", ...}"
}
```

## 3. Update Commands

### Staging Environment

Replace the values in the JSON string with your actual staging credentials.

```bash
aws secretsmanager put-secret-value \
    --secret-id dayoffy/staging/app-config \
    --secret-string '{"SLACK_BOT_TOKEN":"REPLACE_ME","SLACK_APP_TOKEN":"REPLACE_ME","SLACK_SIGNING_SECRET":"REPLACE_ME","GOOGLE_SHEET_ID":"REPLACE_ME","GOOGLE_SHEETS_CREDENTIALS_JSON":"REPLACE_ME_ESCAPED_JSON"}' \
    --region us-east-1
```


### Production Environment

Replace the values in the JSON string with your actual production credentials.

```bash
aws secretsmanager put-secret-value \
    --secret-id dayoffy/prod/app-config \
    --secret-string '{"SLACK_BOT_TOKEN":"REPLACE_ME","SLACK_APP_TOKEN":"REPLACE_ME","SLACK_SIGNING_SECRET":"REPLACE_ME","GAS_WEB_APP_URL":"https://script.google.com/...","GAS_SECRET":"REPLACE_ME"}' \
    --region us-east-1
```

## 4. Verification

You can verify the updated secret value with:

```bash
aws secretsmanager get-secret-value --secret-id dayoffy/staging/app-config --region us-east-1
```
