# Low Level Design — AWS Data Processing Pipeline

**Document:** LLD-001
**Version:** 1.0
**Author:** Mourya Padmanabhuni, DevOps Engineer
**Date:** 2026-03-19

---

## 1. Overview

This LLD describes the component-level design of the AWS data processing pipeline. It defines the infrastructure components, data flows, security boundaries, and operational specifications.

## 2. Component Architecture

### 2.1 Data Ingestion Layer

| Component | Service | Specification |
|-----------|---------|---------------|
| Raw Data Store | S3 | `data-platform-{env}-lake/raw/` prefix |
| Encryption | S3 SSE-AES256 | Server-side encryption on all objects |
| Versioning | S3 Versioning | Enabled — supports rollback on bad ingests |
| Event Notification | S3 Event | `s3:ObjectCreated:*` on `raw/` prefix |

### 2.2 Orchestration Layer

| Component | Service | Specification |
|-----------|---------|---------------|
| Trigger Function | AWS Lambda | `python3.11`, 300s timeout, 256MB RAM |
| Execution Role | IAM Role | Least-privilege: S3 GetObject, Glue StartJobRun |
| Retry Config | Lambda | 2 async retries with exponential backoff |
| Dead Letter Queue | SQS DLQ | Failed invocations captured for alerting |

### 2.3 ETL Processing Layer

| Component | Service | Specification |
|-----------|---------|---------------|
| ETL Engine | AWS Glue | Glue 4.0, PySpark, G.1X worker type |
| Data Catalog | Glue Database | `data_catalog` database, auto-crawl on completion |
| Output Location | S3 | `data-platform-{env}-lake/processed/` prefix |
| Bookmark | Glue Job Bookmark | Enabled — prevents duplicate processing |

### 2.4 Storage Layer

| Component | Service | Specification |
|-----------|---------|---------------|
| Processed Data | RDS PostgreSQL 15 | `db.t3.micro` (dev) / `db.r6g.large` (prod) |
| Storage | gp3, 20GB (dev) | Auto-scaling to 60GB |
| Encryption | RDS Encryption | KMS-encrypted at rest |
| Backups | Automated | 1 day retention (dev) / 7 days (prod) |
| Multi-AZ | Disabled (dev) | Enabled in prod |

## 3. Data Flow

```
1. Source system writes file → S3 raw/ prefix
2. S3 ObjectCreated event fires → Lambda trigger invoked
3. Lambda validates file, starts Glue job with source/target args
4. Glue ETL reads raw file → transforms → writes to processed/
5. Glue updates Data Catalog with new schema/partitions
6. Post-processing Lambda (optional) → loads processed data into RDS
7. Prometheus metrics pushed → Grafana dashboard updated
```

## 4. IAM Design

### 4.1 Lambda Execution Role

```
Allow: s3:GetObject, s3:ListBucket on arn:aws:s3:::data-platform-*
Allow: glue:StartJobRun, glue:GetJobRun on *
Allow: logs:CreateLogGroup, logs:PutLogEvents on arn:aws:logs:*
Deny: s3:DeleteObject (explicit deny)
Deny: s3:PutBucketPolicy (explicit deny)
```

### 4.2 Glue Service Role

```
Allow: s3:GetObject, s3:PutObject on arn:aws:s3:::data-platform-*/raw/*
Allow: s3:PutObject on arn:aws:s3:::data-platform-*/processed/*
Allow: glue:GetDatabase, glue:CreateTable, glue:UpdateTable
Allow: logs:CreateLogGroup, logs:PutLogEvents
```

## 5. Monitoring Specifications

| Metric | Source | Alert Threshold |
|--------|--------|----------------|
| Pipeline throughput | Prometheus pushgateway | < 100 records/10min → Warning |
| Lambda error rate | CloudWatch → Prometheus | > 5% in 5min → Critical |
| Glue job status | EventBridge → Prometheus | FAILED → Critical (immediate) |
| S3 PUT rate | CloudWatch → Prometheus | 0 PUTs in 30min → Warning |
| RDS connections | CloudWatch → Prometheus | > 80 connections → Warning |

## 6. Security Controls

- All S3 buckets: Public access block enabled, bucket policy restricts to VPC endpoints
- Lambda: VPC-attached (prod), security group allows only Glue/RDS egress
- RDS: No public access, security group allows Lambda SG inbound only
- All data at rest: AES-256 encrypted (S3 SSE, RDS KMS)
- All IAM: No wildcard resource ARNs except where required by AWS service

## 7. Environment Differences

| Aspect | Dev | Prod |
|--------|-----|------|
| RDS instance | db.t3.micro | db.r6g.large |
| Multi-AZ | No | Yes |
| RDS backup retention | 1 day | 7 days |
| Deletion protection | No | Yes |
| Glue workers | G.025X (minimal) | G.1X (2 workers) |
| S3 lifecycle raw/ | 30d IA, 90d Glacier | 30d IA, 90d Glacier |
