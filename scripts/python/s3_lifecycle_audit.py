#!/usr/bin/env python3
"""
s3_lifecycle_audit.py
Audits S3 bucket lifecycle configuration for compliance with data retention policies.

Usage:
    python s3_lifecycle_audit.py --bucket my-data-lake --region eu-west-2
"""

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Optional

try:
    import boto3
except ImportError:
    boto3 = None  # type: ignore


@dataclass
class LifecycleAuditResult:
    bucket: str
    rule_count: int
    compliant: bool
    issues: list
    rules_summary: list


def audit_lifecycle_configuration(bucket_name: str, region: str) -> LifecycleAuditResult:
    """Audit S3 bucket lifecycle rules for data platform compliance."""
    if boto3 is None:
        print("boto3 not installed.", file=sys.stderr)
        sys.exit(1)
    s3 = boto3.client("s3", region_name=region)

    issues = []
    rules_summary = []

    try:
        response = s3.get_bucket_lifecycle_configuration(Bucket=bucket_name)
        rules = response.get("Rules", [])
    except Exception as e:
        if "NoSuchLifecycleConfiguration" in str(e):
            return LifecycleAuditResult(
                bucket=bucket_name,
                rule_count=0,
                compliant=False,
                issues=["No lifecycle configuration found — data lake requires lifecycle rules"],
                rules_summary=[],
            )
        raise

    has_raw_rule = False
    has_processed_rule = False

    for rule in rules:
        rule_id = rule.get("ID", "unknown")
        status = rule.get("Status", "Disabled")
        filter_prefix = rule.get("Filter", {}).get("Prefix", "")
        transitions = rule.get("Transitions", [])
        expiration = rule.get("Expiration", {})

        rule_info = {
            "id": rule_id,
            "status": status,
            "prefix": filter_prefix,
            "transitions": [
                {"days": t.get("Days"), "storage_class": t.get("StorageClass")}
                for t in transitions
            ],
            "expiration_days": expiration.get("Days"),
        }
        rules_summary.append(rule_info)

        if status != "Enabled":
            issues.append(f"Rule '{rule_id}' is Disabled — lifecycle not enforced")

        if "raw/" in filter_prefix:
            has_raw_rule = True
            if not transitions:
                issues.append(f"Rule '{rule_id}' for raw/ has no transition — objects won't move to cheaper storage")

        if "processed/" in filter_prefix:
            has_processed_rule = True

    if not has_raw_rule:
        issues.append("No lifecycle rule for 'raw/' prefix — raw data storage costs not managed")
    if not has_processed_rule:
        issues.append("No lifecycle rule for 'processed/' prefix — processed data retention not configured")

    return LifecycleAuditResult(
        bucket=bucket_name,
        rule_count=len(rules),
        compliant=len(issues) == 0,
        issues=issues,
        rules_summary=rules_summary,
    )


def main():
    parser = argparse.ArgumentParser(description="S3 Lifecycle Configuration Audit")
    parser.add_argument("--bucket", required=True, help="S3 bucket to audit")
    parser.add_argument("--region", default="eu-west-2", help="AWS region")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    result = audit_lifecycle_configuration(args.bucket, args.region)

    if args.json:
        print(json.dumps(result.__dict__, indent=2))
    else:
        print(f"\n=== S3 Lifecycle Audit: {result.bucket} ===")
        print(f"Rules found: {result.rule_count}")
        print(f"Compliant: {'YES' if result.compliant else 'NO'}")
        if result.issues:
            print("\nIssues:")
            for issue in result.issues:
                print(f"  ✗ {issue}")
        else:
            print("\n  ✓ All lifecycle rules compliant")

    sys.exit(0 if result.compliant else 1)


if __name__ == "__main__":
    main()
