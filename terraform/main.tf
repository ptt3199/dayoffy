terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

locals {
  common_tags = {
    Project   = var.project_name
    ManagedBy = "Terraform"
  }
}

# -----------------------------------------------------------------------------
# ECR Repository
# -----------------------------------------------------------------------------
resource "aws_ecr_repository" "app_repo" {
  name                 = "${var.project_name}-repo"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = local.common_tags
}

# -----------------------------------------------------------------------------
# DynamoDB Tables (On-Demand)
# -----------------------------------------------------------------------------
resource "aws_dynamodb_table" "requests_prod" {
  name         = "${var.project_name}_requests"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }

  attribute {
    name = "created_by"
    type = "S"
  }

  attribute {
    name = "start_date"
    type = "S"
  }

  global_secondary_index {
    name            = "GSI_UserDate"
    hash_key        = "created_by"
    range_key       = "start_date"
    projection_type = "ALL"
  }

  tags = local.common_tags
}

resource "aws_dynamodb_table" "requests_staging" {
  name         = "${var.project_name}_requests_staging"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }

  attribute {
    name = "created_by"
    type = "S"
  }

  attribute {
    name = "start_date"
    type = "S"
  }

  global_secondary_index {
    name            = "GSI_UserDate"
    hash_key        = "created_by"
    range_key       = "start_date"
    projection_type = "ALL"
  }

  tags = local.common_tags
}

# -----------------------------------------------------------------------------
# Secrets Manager
# -----------------------------------------------------------------------------
resource "aws_secretsmanager_secret" "app_config_prod" {
  name = "${var.project_name}/prod/app-config"
  tags = local.common_tags
}

resource "aws_secretsmanager_secret_version" "app_config_prod_val" {
  secret_id = aws_secretsmanager_secret.app_config_prod.id
  secret_string = jsonencode({
    SLACK_BOT_TOKEN      = "CHANGEME"
    SLACK_APP_TOKEN      = "CHANGEME"
    SLACK_SIGNING_SECRET = "CHANGEME"
    GAS_WEB_APP_URL      = "CHANGEME"
    GAS_SECRET           = "CHANGEME"
  })

  lifecycle {
    ignore_changes = [secret_string]
  }
}

resource "aws_secretsmanager_secret" "app_config_staging" {
  name = "${var.project_name}/staging/app-config"
  tags = local.common_tags
}

resource "aws_secretsmanager_secret_version" "app_config_staging_val" {
  secret_id = aws_secretsmanager_secret.app_config_staging.id
  secret_string = jsonencode({
    SLACK_BOT_TOKEN      = "CHANGEME"
    SLACK_APP_TOKEN      = "CHANGEME"
    SLACK_SIGNING_SECRET = "CHANGEME"
    GAS_WEB_APP_URL      = "CHANGEME"
    GAS_SECRET           = "CHANGEME"
  })

  lifecycle {
    ignore_changes = [secret_string]
  }
}

# -----------------------------------------------------------------------------
# IAM Roles
# -----------------------------------------------------------------------------

# --- Access Role (Instance Role) ---
# Allows the App Runner instance to access AWS resources (DynamoDB, Secrets)

resource "aws_iam_role" "app_instance_role" {
  name = "${var.project_name}-instance-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "tasks.apprunner.amazonaws.com"
        }
      }
    ]
  })
}

resource "aws_iam_policy" "app_instance_policy" {
  name = "${var.project_name}-instance-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        # Allow access to DynamoDB Tables
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query",
          "dynamodb:Scan"
        ]
        Resource = [
          aws_dynamodb_table.requests_prod.arn,
          "${aws_dynamodb_table.requests_prod.arn}/index/*",
          aws_dynamodb_table.requests_staging.arn,
          "${aws_dynamodb_table.requests_staging.arn}/index/*"
        ]
      },
      {
        # Allow access to Secrets
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = [
          aws_secretsmanager_secret.app_config_prod.arn,
          aws_secretsmanager_secret.app_config_staging.arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "app_instance_attach" {
  role       = aws_iam_role.app_instance_role.name
  policy_arn = aws_iam_policy.app_instance_policy.arn
}

# --- Build Role (Access Role) ---
# Allows App Runner to pull from ECR

resource "aws_iam_role" "app_build_role" {
  name = "${var.project_name}-build-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "build.apprunner.amazonaws.com"
        }
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "app_build_attach" {
  role       = aws_iam_role.app_build_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
}

# -----------------------------------------------------------------------------
# App Runner Services
# -----------------------------------------------------------------------------

# --- Staging ---
resource "aws_apprunner_service" "service_staging" {
  service_name = "${var.project_name}-app-staging"

  source_configuration {
    authentication_configuration {
      access_role_arn = aws_iam_role.app_build_role.arn
    }
    auto_deployments_enabled = true

    image_repository {
      image_identifier      = "${aws_ecr_repository.app_repo.repository_url}:latest"
      image_repository_type = "ECR"
      image_configuration {
        port = "8000"
        runtime_environment_variables = {
          ENVIRONMENT             = "staging"
          DYNAMODB_TABLE          = aws_dynamodb_table.requests_staging.name
          SLACK_REPORT_CHANNEL_ID = "C0996UKEGMU"
          SLACK_MANAGER_ID        = "U0944QQVD9B"
        }
        runtime_environment_secrets = {
          SLACK_BOT_TOKEN      = "${aws_secretsmanager_secret.app_config_staging.arn}:SLACK_BOT_TOKEN::"
          SLACK_APP_TOKEN      = "${aws_secretsmanager_secret.app_config_staging.arn}:SLACK_APP_TOKEN::"
          SLACK_SIGNING_SECRET = "${aws_secretsmanager_secret.app_config_staging.arn}:SLACK_SIGNING_SECRET::"
          GAS_WEB_APP_URL      = "${aws_secretsmanager_secret.app_config_staging.arn}:GAS_WEB_APP_URL::"
          GAS_SECRET           = "${aws_secretsmanager_secret.app_config_staging.arn}:GAS_SECRET::"
        }
      }
    }
  }

  instance_configuration {
    instance_role_arn = aws_iam_role.app_instance_role.arn
  }

  lifecycle {
    ignore_changes = [source_configuration[0].image_repository[0].image_identifier]
  }

  tags = local.common_tags
}

# --- Production ---
resource "aws_apprunner_service" "service_prod" {
  service_name = "${var.project_name}-app-prod"

  source_configuration {
    authentication_configuration {
      access_role_arn = aws_iam_role.app_build_role.arn
    }
    auto_deployments_enabled = true

    image_repository {
      image_identifier      = "${aws_ecr_repository.app_repo.repository_url}:latest"
      image_repository_type = "ECR"
      image_configuration {
        port = "8000"
        runtime_environment_variables = {
          ENVIRONMENT             = "production"
          DYNAMODB_TABLE          = aws_dynamodb_table.requests_prod.name
          SLACK_REPORT_CHANNEL_ID = "GQPEL7HU3"
          SLACK_MANAGER_ID        = "U0809Q6LT6W"
        }
        runtime_environment_secrets = {
          SLACK_BOT_TOKEN      = "${aws_secretsmanager_secret.app_config_prod.arn}:SLACK_BOT_TOKEN::"
          SLACK_APP_TOKEN      = "${aws_secretsmanager_secret.app_config_prod.arn}:SLACK_APP_TOKEN::"
          SLACK_SIGNING_SECRET = "${aws_secretsmanager_secret.app_config_prod.arn}:SLACK_SIGNING_SECRET::"
          GAS_WEB_APP_URL      = "${aws_secretsmanager_secret.app_config_prod.arn}:GAS_WEB_APP_URL::"
          GAS_SECRET           = "${aws_secretsmanager_secret.app_config_prod.arn}:GAS_SECRET::"
        }
      }
    }
  }

  instance_configuration {
    instance_role_arn = aws_iam_role.app_instance_role.arn
  }

  lifecycle {
    ignore_changes = [source_configuration[0].image_repository[0].image_identifier]
  }

  tags = local.common_tags
}
