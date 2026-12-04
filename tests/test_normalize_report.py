"""
Unit tests for report normalization, schema validation, sensitive data redaction,
timestamp parsing, and deterministic key generation.
"""

import json
from pathlib import Path
import pytest
import jsonschema

from src.normalize_report import (
    DEFAULT_SCHEMA_PATH,
    generate_issue_key,
    normalize_report,
    normalize_timestamp,
    redact_sensitive_data,
    validate_report,
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
SAMPLE_REPORT_FILE = FIXTURES_DIR / "sample_diagnostic_report.json"


@pytest.fixture
def sample_report_dict():
    with open(SAMPLE_REPORT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def test_schema_validation_valid(sample_report_dict):
    """Ensure the sample diagnostic report validates cleanly against the JSON schema."""
    validate_report(sample_report_dict)


def test_schema_validation_missing_required_field(sample_report_dict):
    """Validation must fail when required fields like test_run_id are missing."""
    del sample_report_dict["test_run_id"]
    with pytest.raises(jsonschema.ValidationError):
        validate_report(sample_report_dict)


def test_schema_validation_invalid_uri(sample_report_dict):
    """Validation must fail if tested_url is not a string."""
    sample_report_dict["tested_url"] = 12345
    with pytest.raises(jsonschema.ValidationError):
        validate_report(sample_report_dict)


def test_missing_optional_fields():
    """Ensure report normalizes successfully even when optional blocks are absent."""
    minimal_report = {
        "test_run_id": "diag_minimal_001",
        "tested_url": "https://myklaticrete.com/",
        "final_url": "https://myklaticrete.com/",
        "page_title": "MYK Laticrete Minimal",
        "test_timestamp": "2026-10-15T02:00:00Z",
        "console_errors": [],
        "failed_requests": [],
    }
    normalized = normalize_report(minimal_report)
    assert normalized.test_run.test_run_id == "diag_minimal_001"
    assert normalized.test_run.browser_version == "Unknown"
    assert normalized.test_run.viewport_width is None
    assert normalized.test_run.viewport_height is None
    assert normalized.test_run.console_error_count == 0
    assert normalized.test_run.failed_request_count == 0
    assert len(normalized.findings) == 0


def test_timestamp_normalization():
    """Verify conversion of timestamps with timezone offsets (+05:30, -08:00, Z) to UTC ISO 8601."""
    # IST (+05:30)
    utc_time, prov = normalize_timestamp("2026-10-15T02:22:06+05:30")
    assert utc_time == "2026-10-14T20:52:06Z"
    assert "+05:30" in prov

    # UTC with Z
    utc_time_z, prov_z = normalize_timestamp("2026-10-14T20:52:06Z")
    assert utc_time_z == "2026-10-14T20:52:06Z"

    # Pacific Daylight Time (-07:00)
    utc_pdt, _ = normalize_timestamp("2026-10-14T13:52:06-07:00")
    assert utc_pdt == "2026-10-14T20:52:06Z"

    # Empty or invalid string defaults to valid UTC now
    utc_invalid, prov_err = normalize_timestamp("invalid-date")
    assert utc_invalid.endswith("Z")
    assert "parse_error" in prov_err


def test_redact_sensitive_data():
    """Verify redaction of credentials, cookies, tokens, and query params."""
    # Bearer and Basic auth
    text_auth = "Request failed with Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.secret and Basic dXNlcjpwYXNz"
    redacted = redact_sensitive_data(text_auth)
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "Bearer [REDACTED]" in redacted
    assert "Basic [REDACTED]" in redacted

    # Cookies
    text_cookie = "Headers: Cookie: PHPSESSID=123456789; secret_val=abcd;"
    redacted_cookie = redact_sensitive_data(text_cookie)
    assert "PHPSESSID" not in redacted_cookie
    assert "Cookie: [REDACTED]" in redacted_cookie

    # Sensitive query params in URL
    text_url = "Failed webhook: https://api.example.com/callback?token=mysecret123&user=john&password=supersecret"
    redacted_url = redact_sensitive_data(text_url)
    assert "mysecret123" not in redacted_url
    assert "supersecret" not in redacted_url
    assert "token=%5BREDACTED%5D" in redacted_url or "token=[REDACTED]" in redacted_url
    assert "user=john" in redacted_url  # non-sensitive preserved

    # Form JSON password
    text_json = '{"username": "admin", "password": "SuperSecretPassword!"}'
    redacted_json = redact_sensitive_data(text_json)
    assert "SuperSecretPassword!" not in redacted_json
    assert '"password": "[REDACTED]"' in redacted_json


def test_deterministic_issue_keys():
    """Verify identical error signatures produce identical issue keys, stripping volatile line numbers."""
    key1 = generate_issue_key("javascript", ["ReferenceError", "Uncaught ReferenceError: initAll is not defined at myklaticrete.com:56:57"])
    key2 = generate_issue_key("javascript", ["ReferenceError", "Uncaught ReferenceError: initAll is not defined at myklaticrete.com:99:11"])
    assert key1 == key2
    assert key1.startswith("ISSUE-JAVA-")


def test_safe_handling_empty_findings():
    """Store successful test runs even when no findings are produced."""
    clean_report = {
        "test_run_id": "diag_clean_run_999",
        "tested_url": "https://myklaticrete.com/",
        "final_url": "https://myklaticrete.com/",
        "page_title": "Clean Site Run",
        "test_timestamp": "2026-10-15T02:30:00Z",
        "console_errors": [],
        "failed_requests": [],
        "environment": {
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/156.0.0.0",
            "viewport": {"width": 1280, "height": 800}
        }
    }
    normalized = normalize_report(clean_report)
    assert normalized.test_run.run_status == "SUCCESS"
    assert normalized.test_run.console_error_count == 0
    assert normalized.test_run.failed_request_count == 0
    assert len(normalized.findings) == 0
    # to_row output must still match the 14 columns of Test_Runs
    row = normalized.test_run.to_row()
    assert len(row) == 14
    assert row[0] == "diag_clean_run_999"


def test_differentiate_confirmed_vs_observation_and_lighthouse_filtering(sample_report_dict):
    """
    Ensure confirmed defects (e.g. initAll ReferenceError) have high severity and confirmed status,
    while non-defect Lighthouse audits (e.g. general best practices) are not classified as defects.
    """
    normalized = normalize_report(sample_report_dict)
    
    # Check console error finding
    js_findings = [f for f in normalized.findings if f.category == "javascript"]
    assert len(js_findings) == 1
    assert js_findings[0].severity == "high"
    assert js_findings[0].confidence == "confirmed"
    assert "initAll" in js_findings[0].title

    # Check that not all Lighthouse findings became high-severity defects
    lh_findings = [f for f in normalized.findings if "lighthouse" in f.source_tool]
    # In sample_report_dict we have 4 lighthouse failures, but only actionable ones (meta-viewport, crawlable-anchors, aria-hidden-focus) are converted
    for lhf in lh_findings:
        assert lhf.severity in ("medium", "low")
        if lhf.category == "seo" and "meta-viewport" in lhf.title:
            assert lhf.confidence == "confirmed"
