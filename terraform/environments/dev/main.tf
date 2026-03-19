# Dev Environment — AWS Data Processing Platform
# Wires together all Terraform modules for the development environment

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket         = "mourya-terraform-state-dev"
    key            = "aws-data-platform/dev/terraform.tfstate"
    region         = "eu-west-2"
    encrypt        = true
    dynamodb_table = "terraform-state-lock"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "dev"
      Project     = "aws-data-platform-poc"
      ManagedBy   = "Terraform"
      Owner       = "DevOps"
    }
  }
}

locals {
  env    = "dev"
  prefix = "data-platform-${local.env}"
}

# ── S3 Data Lake ──────────────────────────────────────────────────────────────
module "s3_data_lake" {
  source      = "../../modules/s3_data_lake"
  bucket_name = "${local.prefix}-lake"
  environment = local.env
  tags = {
    Component = "DataLake"
  }
}

# ── Lambda Trigger ────────────────────────────────────────────────────────────
module "lambda_trigger" {
  source        = "../../modules/lambda_trigger"
  function_name = "${local.prefix}-pipeline-trigger"
  s3_bucket_arn = module.s3_data_lake.bucket_arn
  s3_bucket_id  = module.s3_data_lake.bucket_id
  glue_job_name = "${local.prefix}-etl-job"
  environment   = local.env
  tags = {
    Component = "PipelineTrigger"
  }
}

# ── RDS PostgreSQL ────────────────────────────────────────────────────────────
module "rds_postgres" {
  source      = "../../modules/rds_postgres"
  identifier  = "${local.prefix}-postgres"
  db_name     = "dataplatform"
  db_username = var.db_username
  db_password = var.db_password
  vpc_id      = var.vpc_id
  subnet_ids  = var.private_subnet_ids
  environment = local.env
  tags = {
    Component = "ProcessedDataStore"
  }
}
