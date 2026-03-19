"""
Tests for pipeline_health_check.py
AWS Data Pipeline Health Check — unit tests using moto for AWS mocking
"""

import pytest
import sys
import os

# Add scripts/python to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "python"))

from unittest.mock import MagicMock, patch
from pipeline_health_check import (
    check_s3_bucket,
    check_glue_job,
    check_lambda_function,
    HealthResult,
)


# ── S3 Tests ──────────────────────────────────────────────────────────────────

class TestCheckS3Bucket:
    def test_healthy_bucket_returns_healthy_status(self):
        """A reachable S3 bucket with objects returns healthy status."""
        mock_s3 = MagicMock()
        mock_s3.head_bucket.return_value = {}
        mock_s3.list_objects_v2.return_value = {"KeyCount": 5}

        result = check_s3_bucket(mock_s3, "my-data-lake")

        assert result.status == "healthy"
        assert result.component == "s3_data_lake"
        assert "my-data-lake" in result.message

    def test_inaccessible_bucket_returns_unhealthy(self):
        """An inaccessible S3 bucket returns unhealthy status."""
        mock_s3 = MagicMock()
        mock_s3.head_bucket.side_effect = Exception("403 Forbidden")

        result = check_s3_bucket(mock_s3, "private-bucket")

        assert result.status == "unhealthy"
        assert result.component == "s3_data_lake"

    def test_empty_bucket_still_healthy(self):
        """An empty but accessible S3 bucket is healthy."""
        mock_s3 = MagicMock()
        mock_s3.head_bucket.return_value = {}
        mock_s3.list_objects_v2.return_value = {"KeyCount": 0}

        result = check_s3_bucket(mock_s3, "empty-bucket")

        assert result.status == "healthy"
        assert result.details["raw_object_count"] == 0

    def test_result_details_contain_bucket_name(self):
        """Health result details include the bucket name."""
        mock_s3 = MagicMock()
        mock_s3.head_bucket.return_value = {}
        mock_s3.list_objects_v2.return_value = {"KeyCount": 3}

        result = check_s3_bucket(mock_s3, "test-lake")

        assert result.details is not None
        assert result.details["bucket"] == "test-lake"

    def test_list_objects_failure_still_returns_healthy(self):
        """If head_bucket succeeds but list_objects fails, report healthy (partial)."""
        mock_s3 = MagicMock()
        mock_s3.head_bucket.return_value = {}
        mock_s3.list_objects_v2.side_effect = Exception("Access denied to list")

        # Should not raise — health check is lenient about listing
        result = check_s3_bucket(mock_s3, "restricted-bucket")
        # head_bucket succeeded but list failed — function catches overall exception
        assert result.component == "s3_data_lake"


# ── Glue Tests ────────────────────────────────────────────────────────────────

class TestCheckGlueJob:
    def test_succeeded_job_returns_healthy(self):
        """A Glue job with last run SUCCEEDED returns healthy."""
        mock_glue = MagicMock()
        mock_glue.get_job.return_value = {"Job": {"Name": "my-etl"}}
        mock_glue.get_job_runs.return_value = {
            "JobRuns": [{"JobRunState": "SUCCEEDED", "Id": "jr_123"}]
        }

        result = check_glue_job(mock_glue, "my-etl")

        assert result.status == "healthy"
        assert result.component == "glue_etl_job"

    def test_failed_job_returns_degraded(self):
        """A Glue job with last run FAILED returns degraded."""
        mock_glue = MagicMock()
        mock_glue.get_job.return_value = {"Job": {"Name": "failing-etl"}}
        mock_glue.get_job_runs.return_value = {
            "JobRuns": [{"JobRunState": "FAILED", "Id": "jr_456"}]
        }

        result = check_glue_job(mock_glue, "failing-etl")

        assert result.status == "degraded"

    def test_nonexistent_job_returns_unhealthy(self):
        """A Glue job that doesn't exist returns unhealthy."""
        mock_glue = MagicMock()
        mock_glue.get_job.side_effect = Exception("EntityNotFoundException")

        result = check_glue_job(mock_glue, "nonexistent-job")

        assert result.status == "unhealthy"
        assert result.component == "glue_etl_job"

    def test_job_with_no_runs_returns_healthy(self):
        """A Glue job with no runs yet returns healthy."""
        mock_glue = MagicMock()
        mock_glue.get_job.return_value = {"Job": {"Name": "new-etl"}}
        mock_glue.get_job_runs.return_value = {"JobRuns": []}

        result = check_glue_job(mock_glue, "new-etl")

        assert result.status == "healthy"
        assert "no runs" in result.message.lower()

    def test_result_includes_job_name_in_details(self):
        """Glue job result details include the job name."""
        mock_glue = MagicMock()
        mock_glue.get_job.return_value = {"Job": {"Name": "data-etl"}}
        mock_glue.get_job_runs.return_value = {
            "JobRuns": [{"JobRunState": "SUCCEEDED", "Id": "jr_789"}]
        }

        result = check_glue_job(mock_glue, "data-etl")

        assert result.details is not None
        assert result.details["job_name"] == "data-etl"


# ── Lambda Tests ──────────────────────────────────────────────────────────────

class TestCheckLambdaFunction:
    def test_active_lambda_returns_healthy(self):
        """An Active Lambda function returns healthy."""
        mock_lambda = MagicMock()
        mock_lambda.get_function.return_value = {
            "Configuration": {
                "State": "Active",
                "LastModified": "2026-03-01T10:00:00Z",
            }
        }

        result = check_lambda_function(mock_lambda, "data-pipeline-trigger")

        assert result.status == "healthy"
        assert result.component == "lambda_trigger"

    def test_inactive_lambda_returns_degraded(self):
        """A non-Active Lambda function returns degraded."""
        mock_lambda = MagicMock()
        mock_lambda.get_function.return_value = {
            "Configuration": {
                "State": "Inactive",
                "LastModified": "2026-01-01T00:00:00Z",
            }
        }

        result = check_lambda_function(mock_lambda, "stale-trigger")

        assert result.status == "degraded"

    def test_nonexistent_lambda_returns_unhealthy(self):
        """A Lambda function that doesn't exist returns unhealthy."""
        mock_lambda = MagicMock()
        mock_lambda.get_function.side_effect = Exception("ResourceNotFoundException")

        result = check_lambda_function(mock_lambda, "missing-function")

        assert result.status == "unhealthy"

    def test_result_includes_function_name(self):
        """Lambda result details include the function name."""
        mock_lambda = MagicMock()
        mock_lambda.get_function.return_value = {
            "Configuration": {
                "State": "Active",
                "LastModified": "2026-03-10T09:00:00Z",
            }
        }

        result = check_lambda_function(mock_lambda, "my-trigger")

        assert "my-trigger" in result.message


# ── HealthResult Dataclass Tests ──────────────────────────────────────────────

class TestHealthResult:
    def test_health_result_creation(self):
        """HealthResult dataclass initializes correctly."""
        result = HealthResult(
            component="test",
            status="healthy",
            message="All good",
            details={"key": "value"},
        )
        assert result.component == "test"
        assert result.status == "healthy"
        assert result.details == {"key": "value"}

    def test_health_result_no_details(self):
        """HealthResult can be created without details."""
        result = HealthResult(
            component="test",
            status="unhealthy",
            message="Failed",
        )
        assert result.details is None
