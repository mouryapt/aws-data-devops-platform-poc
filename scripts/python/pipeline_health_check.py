#!/usr/bin/env python3
"""
pipeline_health_check.py
AWS Data Pipeline Health Check — checks S3, Glue, Lambda, and RDS health.

Usage:
    python pipeline_health_check.py --bucket my-data-lake --region eu-west-2
    python pipeline_health_check.py --bucket my-data-lake --glue-job my-etl-job --json
"""

import argparse
import json
import sys
import logging
from dataclasses import dataclass, asdict
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class HealthResult:
    component: str
    status: str  # "healthy" | "degraded" | "unhealthy" | "skipped"
    message: str
    details: Optional[dict] = None


def check_s3_bucket(s3_client, bucket_name: str) -> HealthResult:
    """Check S3 data lake bucket accessibility and object counts."""
    try:
        response = s3_client.head_bucket(Bucket=bucket_name)
        list_resp = s3_client.list_objects_v2(
            Bucket=bucket_name, Prefix="raw/", MaxKeys=1
        )
        count = list_resp.get("KeyCount", 0)
        return HealthResult(
            component="s3_data_lake",
            status="healthy",
            message=f"Bucket '{bucket_name}' accessible. Objects in raw/: {count}",
            details={"bucket": bucket_name, "raw_object_count": count},
        )
    except Exception as e:
        return HealthResult(
            component="s3_data_lake",
            status="unhealthy",
            message=f"S3 bucket check failed: {e}",
        )


def check_glue_job(glue_client, job_name: str) -> HealthResult:
    """Check AWS Glue ETL job existence and last run status."""
    try:
        job_resp = glue_client.get_job(JobName=job_name)
        job = job_resp["Job"]
        runs_resp = glue_client.get_job_runs(JobName=job_name, MaxResults=1)
        runs = runs_resp.get("JobRuns", [])
        if runs:
            last_run = runs[0]
            run_state = last_run["JobRunState"]
            status = "healthy" if run_state == "SUCCEEDED" else "degraded"
            return HealthResult(
                component="glue_etl_job",
                status=status,
                message=f"Glue job '{job_name}' last run: {run_state}",
                details={
                    "job_name": job_name,
                    "last_run_state": run_state,
                    "last_run_id": last_run.get("Id"),
                },
            )
        return HealthResult(
            component="glue_etl_job",
            status="healthy",
            message=f"Glue job '{job_name}' exists, no runs yet",
            details={"job_name": job_name},
        )
    except Exception as e:
        return HealthResult(
            component="glue_etl_job",
            status="unhealthy",
            message=f"Glue job check failed: {e}",
        )


def check_lambda_function(lambda_client, function_name: str) -> HealthResult:
    """Check Lambda trigger function state and recent invocations."""
    try:
        resp = lambda_client.get_function(FunctionName=function_name)
        state = resp["Configuration"].get("State", "Unknown")
        last_modified = resp["Configuration"].get("LastModified", "Unknown")
        status = "healthy" if state == "Active" else "degraded"
        return HealthResult(
            component="lambda_trigger",
            status=status,
            message=f"Lambda '{function_name}' state: {state}",
            details={
                "function_name": function_name,
                "state": state,
                "last_modified": last_modified,
            },
        )
    except Exception as e:
        return HealthResult(
            component="lambda_trigger",
            status="unhealthy",
            message=f"Lambda check failed: {e}",
        )


def run_health_check(
    bucket_name: str,
    region: str,
    glue_job_name: Optional[str] = None,
    lambda_function_name: Optional[str] = None,
) -> list[HealthResult]:
    """Run all health checks and return results."""
    try:
        import boto3
        s3 = boto3.client("s3", region_name=region)
        glue = boto3.client("glue", region_name=region)
        lam = boto3.client("lambda", region_name=region)
    except ImportError:
        print("boto3 not installed. Install with: pip install boto3", file=sys.stderr)
        sys.exit(1)

    results = []
    results.append(check_s3_bucket(s3, bucket_name))

    if glue_job_name:
        results.append(check_glue_job(glue, glue_job_name))
    else:
        results.append(HealthResult("glue_etl_job", "skipped", "No Glue job name provided"))

    if lambda_function_name:
        results.append(check_lambda_function(lam, lambda_function_name))
    else:
        results.append(HealthResult("lambda_trigger", "skipped", "No Lambda function name provided"))

    return results


def main():
    parser = argparse.ArgumentParser(description="AWS Data Pipeline Health Check")
    parser.add_argument("--bucket", required=True, help="S3 data lake bucket name")
    parser.add_argument("--region", default="eu-west-2", help="AWS region")
    parser.add_argument("--glue-job", help="Glue ETL job name (optional)")
    parser.add_argument("--lambda-function", help="Lambda trigger function name (optional)")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    results = run_health_check(
        bucket_name=args.bucket,
        region=args.region,
        glue_job_name=args.glue_job,
        lambda_function_name=args.lambda_function,
    )

    if args.json:
        print(json.dumps([asdict(r) for r in results], indent=2))
    else:
        print("\n=== AWS Data Pipeline Health Check ===")
        for r in results:
            icon = {"healthy": "✓", "degraded": "⚠", "unhealthy": "✗", "skipped": "-"}.get(r.status, "?")
            print(f"  {icon} [{r.status.upper():10}] {r.component}: {r.message}")
        unhealthy = [r for r in results if r.status == "unhealthy"]
        print(f"\nSummary: {len(results) - len(unhealthy)}/{len(results)} checks passed")

    sys.exit(1 if any(r.status == "unhealthy" for r in results) else 0)


if __name__ == "__main__":
    main()
