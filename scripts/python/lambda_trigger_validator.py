#!/usr/bin/env python3
"""
lambda_trigger_validator.py
Validates Lambda function configuration for S3 event-driven data pipeline triggers.

Usage:
    python lambda_trigger_validator.py --function data-pipeline-trigger --region eu-west-2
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
class ValidationResult:
    function_name: str
    valid: bool
    checks: dict
    warnings: list


def validate_lambda_trigger(
    function_name: str,
    region: str,
    expected_runtime: str = "python3.11",
    min_timeout: int = 60,
    min_memory: int = 128,
) -> ValidationResult:
    """Validate Lambda trigger function configuration."""
    if boto3 is None:
        print("boto3 not installed.", file=sys.stderr)
        sys.exit(1)
    lam = boto3.client("lambda", region_name=region)

    checks = {}
    warnings = []

    try:
        resp = lam.get_function(FunctionName=function_name)
        config = resp["Configuration"]

        # Check function state
        state = config.get("State", "Unknown")
        checks["function_active"] = state == "Active"
        if state != "Active":
            warnings.append(f"Function state is '{state}' — expected 'Active'")

        # Check runtime
        runtime = config.get("Runtime", "")
        checks["runtime_valid"] = runtime == expected_runtime
        if runtime != expected_runtime:
            warnings.append(f"Runtime '{runtime}' — expected '{expected_runtime}'")

        # Check timeout
        timeout = config.get("Timeout", 0)
        checks["timeout_sufficient"] = timeout >= min_timeout
        if timeout < min_timeout:
            warnings.append(f"Timeout {timeout}s is below minimum {min_timeout}s")

        # Check memory
        memory = config.get("MemorySize", 0)
        checks["memory_sufficient"] = memory >= min_memory
        if memory < min_memory:
            warnings.append(f"Memory {memory}MB is below minimum {min_memory}MB")

        # Check environment variables
        env_vars = config.get("Environment", {}).get("Variables", {})
        checks["glue_job_env_set"] = "GLUE_JOB_NAME" in env_vars
        if "GLUE_JOB_NAME" not in env_vars:
            warnings.append("GLUE_JOB_NAME environment variable not set")

        # Check S3 event source mapping via policy
        try:
            policy_resp = lam.get_policy(FunctionName=function_name)
            policy = json.loads(policy_resp["Policy"])
            statements = policy.get("Statement", [])
            has_s3_trigger = any(
                "s3.amazonaws.com" in str(s.get("Principal", ""))
                for s in statements
            )
            checks["s3_trigger_permission"] = has_s3_trigger
            if not has_s3_trigger:
                warnings.append("No S3 invoke permission found — S3 event trigger may not be configured")
        except Exception:
            checks["s3_trigger_permission"] = False
            warnings.append("Could not verify S3 trigger permission")

    except Exception as e:
        return ValidationResult(
            function_name=function_name,
            valid=False,
            checks={"function_exists": False},
            warnings=[f"Function validation failed: {e}"],
        )

    valid = all(checks.values())
    return ValidationResult(
        function_name=function_name,
        valid=valid,
        checks=checks,
        warnings=warnings,
    )


def main():
    parser = argparse.ArgumentParser(description="Lambda Trigger Validator")
    parser.add_argument("--function", required=True, help="Lambda function name")
    parser.add_argument("--region", default="eu-west-2", help="AWS region")
    parser.add_argument("--runtime", default="python3.11", help="Expected runtime")
    parser.add_argument("--min-timeout", type=int, default=60, help="Minimum timeout seconds")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    result = validate_lambda_trigger(
        args.function, args.region, args.runtime, args.min_timeout
    )

    if args.json:
        print(json.dumps(result.__dict__, indent=2))
    else:
        print(f"\n=== Lambda Trigger Validation: {result.function_name} ===")
        for check, passed in result.checks.items():
            print(f"  {'✓' if passed else '✗'} {check}")
        if result.warnings:
            print("\nWarnings:")
            for w in result.warnings:
                print(f"  ⚠ {w}")
        print(f"\nResult: {'VALID' if result.valid else 'INVALID'}")

    sys.exit(0 if result.valid else 1)


if __name__ == "__main__":
    main()
