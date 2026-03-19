"""
conftest.py — shared pytest fixtures for aws-data-devops-platform-poc tests
"""
import pytest


@pytest.fixture
def sample_s3_lifecycle_rules():
    """Sample compliant S3 lifecycle rules for reuse across tests."""
    return [
        {
            "ID": "raw-data-transition",
            "Status": "Enabled",
            "Filter": {"Prefix": "raw/"},
            "Transitions": [
                {"Days": 30, "StorageClass": "STANDARD_IA"},
                {"Days": 90, "StorageClass": "GLACIER"},
            ],
            "Expiration": {"Days": 365},
        },
        {
            "ID": "processed-data-retention",
            "Status": "Enabled",
            "Filter": {"Prefix": "processed/"},
            "Transitions": [{"Days": 60, "StorageClass": "STANDARD_IA"}],
            "Expiration": {"Days": 730},
        },
    ]


@pytest.fixture
def sample_lambda_config():
    """Sample Lambda function configuration."""
    return {
        "State": "Active",
        "Runtime": "python3.11",
        "Timeout": 300,
        "MemorySize": 256,
        "LastModified": "2026-03-01T10:00:00Z",
        "Environment": {"Variables": {"GLUE_JOB_NAME": "data-platform-dev-etl-job"}},
    }
