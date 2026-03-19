# AWS Data DevOps Platform POC

A production-ready proof-of-concept demonstrating AWS infrastructure for data processing workloads, built with Terraform IaC, Python and Golang automation scripts, Grafana/Prometheus monitoring, and Agile CI/CD delivery.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    AWS Data Processing Platform              │
│                                                             │
│  S3 Data Lake ──► AWS Glue ETL ──► RDS PostgreSQL          │
│       │                                    │                 │
│       └──► Lambda Trigger ────────────────►│                 │
│                                            │                 │
│  Monitoring: Prometheus + Grafana ◄────────┘                │
└─────────────────────────────────────────────────────────────┘
```

## Components

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Data Lake | AWS S3 | Raw/processed data storage with lifecycle policies |
| ETL Pipeline | AWS Glue | Data transformation and cataloguing |
| Event Trigger | AWS Lambda | S3 event-driven pipeline orchestration |
| Database | AWS RDS PostgreSQL | Processed data persistence |
| IaC | Terraform modules | Reproducible infrastructure provisioning |
| Automation | Python + Golang | Health checks, validation, operational scripts |
| Monitoring | Grafana + Prometheus | Observability and alerting |
| CI/CD | GitHub Actions | Terraform plan/apply + test automation |

## Terraform Modules

```
terraform/
├── modules/
│   ├── s3_data_lake/       # S3 bucket with versioning, lifecycle, encryption
│   ├── glue_etl/           # Glue database, crawler, and ETL job
│   ├── lambda_trigger/     # Lambda function with S3 event notification
│   └── rds_postgres/       # RDS PostgreSQL with parameter groups
└── environments/
    └── dev/                # Dev environment wiring all modules together
```

## Quick Start

### Prerequisites
- AWS CLI configured with appropriate credentials
- Terraform >= 1.5
- Python 3.11+
- Go 1.21+

### Deploy Infrastructure

```bash
cd terraform/environments/dev
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

### Run Python Automation Scripts

```bash
pip install -r requirements.txt

# Pipeline health check
python scripts/python/pipeline_health_check.py --bucket my-data-lake --region eu-west-2

# S3 lifecycle audit
python scripts/python/s3_lifecycle_audit.py --bucket my-data-lake

# Lambda trigger validator
python scripts/python/lambda_trigger_validator.py --function data-pipeline-trigger
```

### Run Golang Utility

```bash
cd scripts/golang
go build -o aws-utils ./...
./aws-utils check-s3 --bucket my-data-lake
./aws-utils validate-glue --database data_catalog
```

### Deploy Monitoring Stack

```bash
# Start Prometheus + Grafana (Docker Compose)
cd monitoring
docker-compose up -d

# Access Grafana at http://localhost:3000 (admin/admin)
# Import dashboard from monitoring/grafana/dashboards/data_pipeline_dashboard.json
```

## LLD Documentation

See `lld/` directory for Low Level Design documents:
- `lld/vpc_topology.md` — VPC subnet layout and security group design
- `lld/data_pipeline_lld.md` — End-to-end data pipeline component design
- `lld/iam_roles_lld.md` — IAM role boundaries and permission design

## Testing

```bash
pip install pytest pytest-mock boto3 moto

# Run all 15+ tests
pytest tests/ -v

# With coverage
pytest tests/ -v --cov=scripts/python --cov-report=term-missing
```

## CI/CD Pipeline

GitHub Actions workflow at `.github/workflows/ci.yml` runs on every push:
1. Terraform format check (`terraform fmt -check`)
2. Terraform validate (`terraform validate`)
3. Python linting (`flake8 scripts/python/`)
4. Pytest suite (15+ tests)
5. Golang build and vet
6. On `main` branch: `terraform plan` against dev environment

## Environment Variables

Copy `.env.example` to `.env` and populate:

```bash
cp .env.example .env
```

| Variable | Description |
|----------|-------------|
| `AWS_REGION` | Target AWS region (default: `eu-west-2`) |
| `S3_DATA_LAKE_BUCKET` | S3 bucket name for data lake |
| `RDS_DB_NAME` | RDS database name |
| `PROMETHEUS_PUSHGATEWAY_URL` | Prometheus push gateway endpoint |

## Agile Delivery Notes

This POC was developed following Agile sprint practices:
- User stories mapped to infrastructure components
- Sprint-sized Terraform modules (independently deployable)
- Definition of Done includes monitoring coverage and LLD documentation

---

*Developed by Mourya Padmanabhuni — AWS DevOps Engineer | Data Platform Specialist*
*GitHub: https://github.com/mouryapt*
