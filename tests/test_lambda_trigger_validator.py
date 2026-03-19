"""
Tests for lambda_trigger_validator.py
Lambda Trigger Validation — unit tests using mocks
"""

import pytest
import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "python"))

from unittest.mock import MagicMock, patch
from lambda_trigger_validator import validate_lambda_trigger, ValidationResult


class TestLambdaTriggerValidator:
    def _make_lambda_client(
        self,
        state="Active",
        runtime="python3.11",
        timeout=300,
        memory=256,
        env_vars=None,
        has_s3_policy=True,
        not_found=False,
    ):
        """Helper to create a mocked Lambda client."""
        mock_lambda = MagicMock()
        if not_found:
            mock_lambda.get_function.side_effect = Exception("ResourceNotFoundException")
            return mock_lambda

        mock_lambda.get_function.return_value = {
            "Configuration": {
                "State": state,
                "Runtime": runtime,
                "Timeout": timeout,
                "MemorySize": memory,
                "LastModified": "2026-03-01T10:00:00Z",
                "Environment": {"Variables": env_vars or {"GLUE_JOB_NAME": "my-etl"}},
            }
        }

        if has_s3_policy:
            policy = {
                "Statement": [
                    {
                        "Sid": "AllowS3Invoke",
                        "Principal": {"Service": "s3.amazonaws.com"},
                        "Action": "lambda:InvokeFunction",
                        "Effect": "Allow",
                    }
                ]
            }
            mock_lambda.get_policy.return_value = {"Policy": json.dumps(policy)}
        else:
            mock_lambda.get_policy.side_effect = Exception("ResourceNotFoundException")

        return mock_lambda

    @patch("lambda_trigger_validator.boto3")
    def test_fully_valid_function_passes_all_checks(self, mock_boto3):
        """A properly configured Lambda function passes all validation checks."""
        mock_lambda = self._make_lambda_client()
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("data-pipeline-trigger", "eu-west-2")

        assert result.valid is True
        assert result.checks["function_active"] is True
        assert result.checks["runtime_valid"] is True
        assert result.checks["timeout_sufficient"] is True
        assert result.checks["memory_sufficient"] is True
        assert result.checks["glue_job_env_set"] is True

    @patch("lambda_trigger_validator.boto3")
    def test_nonexistent_function_returns_invalid(self, mock_boto3):
        """A Lambda function that doesn't exist returns invalid result."""
        mock_lambda = self._make_lambda_client(not_found=True)
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("missing-function", "eu-west-2")

        assert result.valid is False
        assert result.checks.get("function_exists") is False

    @patch("lambda_trigger_validator.boto3")
    def test_inactive_state_fails_check(self, mock_boto3):
        """An Inactive Lambda state fails the function_active check."""
        mock_lambda = self._make_lambda_client(state="Inactive")
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("stale-function", "eu-west-2")

        assert result.checks["function_active"] is False
        assert result.valid is False

    @patch("lambda_trigger_validator.boto3")
    def test_wrong_runtime_fails_check(self, mock_boto3):
        """Wrong runtime fails the runtime_valid check."""
        mock_lambda = self._make_lambda_client(runtime="python3.9")
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("old-function", "eu-west-2")

        assert result.checks["runtime_valid"] is False
        assert result.valid is False

    @patch("lambda_trigger_validator.boto3")
    def test_missing_glue_env_var_fails_check(self, mock_boto3):
        """Missing GLUE_JOB_NAME env var fails the glue_job_env_set check."""
        mock_lambda = self._make_lambda_client(env_vars={"OTHER_VAR": "value"})
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("unconfigured-function", "eu-west-2")

        assert result.checks["glue_job_env_set"] is False
        assert result.valid is False
        assert any("GLUE_JOB_NAME" in w for w in result.warnings)

    @patch("lambda_trigger_validator.boto3")
    def test_short_timeout_fails_check(self, mock_boto3):
        """A timeout below the minimum fails the timeout_sufficient check."""
        mock_lambda = self._make_lambda_client(timeout=30)  # below default 60s min
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("timeout-function", "eu-west-2", min_timeout=60)

        assert result.checks["timeout_sufficient"] is False
        assert result.valid is False

    @patch("lambda_trigger_validator.boto3")
    def test_no_s3_policy_fails_check(self, mock_boto3):
        """Missing S3 invoke permission fails the s3_trigger_permission check."""
        mock_lambda = self._make_lambda_client(has_s3_policy=False)
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("no-trigger-function", "eu-west-2")

        assert result.checks["s3_trigger_permission"] is False
        assert result.valid is False

    @patch("lambda_trigger_validator.boto3")
    def test_result_includes_function_name(self, mock_boto3):
        """ValidationResult includes the function name."""
        mock_lambda = self._make_lambda_client()
        mock_boto3.client.return_value = mock_lambda

        result = validate_lambda_trigger("my-pipeline-trigger", "eu-west-2")

        assert result.function_name == "my-pipeline-trigger"
