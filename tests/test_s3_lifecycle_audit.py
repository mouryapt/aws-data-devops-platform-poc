"""
Tests for s3_lifecycle_audit.py
S3 Lifecycle Configuration Audit — unit tests
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "python"))

from unittest.mock import MagicMock, patch
from s3_lifecycle_audit import audit_lifecycle_configuration, LifecycleAuditResult


class TestS3LifecycleAudit:
    def _make_s3_client(self, lifecycle_rules=None, no_config=False):
        """Helper to create a mocked S3 client."""
        mock_s3 = MagicMock()
        if no_config:
            mock_s3.get_bucket_lifecycle_configuration.side_effect = Exception(
                "NoSuchLifecycleConfiguration"
            )
        else:
            mock_s3.get_bucket_lifecycle_configuration.return_value = {
                "Rules": lifecycle_rules or []
            }
        return mock_s3

    @patch("s3_lifecycle_audit.boto3")
    def test_no_lifecycle_config_is_noncompliant(self, mock_boto3):
        """Bucket with no lifecycle config is non-compliant."""
        mock_s3 = self._make_s3_client(no_config=True)
        mock_boto3.client.return_value = mock_s3

        result = audit_lifecycle_configuration("my-bucket", "eu-west-2")

        assert result.compliant is False
        assert result.rule_count == 0
        assert len(result.issues) > 0

    @patch("s3_lifecycle_audit.boto3")
    def test_compliant_rules_pass_audit(self, mock_boto3):
        """Bucket with correct raw/ and processed/ rules is compliant."""
        rules = [
            {
                "ID": "raw-transition",
                "Status": "Enabled",
                "Filter": {"Prefix": "raw/"},
                "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}],
                "Expiration": {"Days": 365},
            },
            {
                "ID": "processed-retention",
                "Status": "Enabled",
                "Filter": {"Prefix": "processed/"},
                "Transitions": [{"Days": 60, "StorageClass": "STANDARD_IA"}],
                "Expiration": {"Days": 730},
            },
        ]
        mock_s3 = self._make_s3_client(lifecycle_rules=rules)
        mock_boto3.client.return_value = mock_s3

        result = audit_lifecycle_configuration("my-bucket", "eu-west-2")

        assert result.compliant is True
        assert result.rule_count == 2
        assert len(result.issues) == 0

    @patch("s3_lifecycle_audit.boto3")
    def test_disabled_rule_flagged_as_issue(self, mock_boto3):
        """A Disabled lifecycle rule is flagged as an issue."""
        rules = [
            {
                "ID": "raw-disabled",
                "Status": "Disabled",
                "Filter": {"Prefix": "raw/"},
                "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}],
                "Expiration": {"Days": 365},
            },
            {
                "ID": "processed-retention",
                "Status": "Enabled",
                "Filter": {"Prefix": "processed/"},
                "Transitions": [],
                "Expiration": {"Days": 730},
            },
        ]
        mock_s3 = self._make_s3_client(lifecycle_rules=rules)
        mock_boto3.client.return_value = mock_s3

        result = audit_lifecycle_configuration("my-bucket", "eu-west-2")

        assert result.compliant is False
        issue_text = " ".join(result.issues)
        assert "Disabled" in issue_text or "disabled" in issue_text.lower()

    @patch("s3_lifecycle_audit.boto3")
    def test_missing_raw_prefix_rule_flagged(self, mock_boto3):
        """Missing raw/ lifecycle rule is flagged."""
        rules = [
            {
                "ID": "processed-only",
                "Status": "Enabled",
                "Filter": {"Prefix": "processed/"},
                "Transitions": [],
                "Expiration": {"Days": 365},
            }
        ]
        mock_s3 = self._make_s3_client(lifecycle_rules=rules)
        mock_boto3.client.return_value = mock_s3

        result = audit_lifecycle_configuration("my-bucket", "eu-west-2")

        assert result.compliant is False
        assert any("raw/" in issue for issue in result.issues)

    @patch("s3_lifecycle_audit.boto3")
    def test_result_includes_rules_summary(self, mock_boto3):
        """Audit result includes a rules_summary list."""
        rules = [
            {
                "ID": "rule-1",
                "Status": "Enabled",
                "Filter": {"Prefix": "raw/"},
                "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}],
                "Expiration": {"Days": 365},
            }
        ]
        mock_s3 = self._make_s3_client(lifecycle_rules=rules)
        mock_boto3.client.return_value = mock_s3

        result = audit_lifecycle_configuration("my-bucket", "eu-west-2")

        assert isinstance(result.rules_summary, list)
        assert len(result.rules_summary) == 1
        assert result.rules_summary[0]["id"] == "rule-1"
