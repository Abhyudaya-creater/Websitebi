"""
Unit tests for SheetsWriter: dry-run mode, idempotency, retry mechanisms, and tab schema formats.
"""

import json
from pathlib import Path
from unittest.mock import MagicMock, call
import pytest

from src.normalize_report import normalize_report
from src.sheets_writer import (
    HEADERS_FINDINGS,
    HEADERS_ISSUE_REGISTER,
    HEADERS_TEST_RUNS,
    HEADERS_URL_INVENTORY,
    SheetsWriter,
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
SAMPLE_REPORT_FILE = FIXTURES_DIR / "sample_diagnostic_report.json"


@pytest.fixture
def sample_report():
    with open(SAMPLE_REPORT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def test_dry_run_mode(sample_report):
    """Dry-run mode must make zero external API calls and report simulated row counts."""
    normalized = normalize_report(sample_report)
    writer = SheetsWriter(spreadsheet_id="test_sheet_123", dry_run=True)

    result = writer.ingest_report(normalized)

    assert result.dry_run is True
    assert result.status == "DRY_RUN"
    assert result.test_runs_written == 1
    assert result.findings_written == len(normalized.findings)
    assert result.issues_updated > 0
    assert result.details["test_run_row"][0] == "diag_klaticrete_20261015_022206"


def test_idempotent_ingestion_skips_duplicates(sample_report):
    """Re-ingesting an existing test_run_id must be skipped to preserve idempotency."""
    normalized = normalize_report(sample_report)
    writer = SheetsWriter(spreadsheet_id="test_sheet_123", dry_run=True)

    # First ingestion
    res1 = writer.ingest_report(normalized)
    assert res1.status == "DRY_RUN"

    # Second ingestion of same report
    res2 = writer.ingest_report(normalized)
    assert res2.status == "SKIPPED_DUPLICATE"
    assert res2.test_runs_written == 0
    assert res2.findings_written == 0


def test_tab_headers_and_row_lengths(sample_report):
    """Verify row lengths strictly match header lengths defined for all 4 tabs."""
    normalized = normalize_report(sample_report)
    test_run_row = normalized.test_run.to_row()
    assert len(test_run_row) == len(HEADERS_TEST_RUNS) == 14

    for f in normalized.findings:
        finding_row = f.to_row()
        assert len(finding_row) == len(HEADERS_FINDINGS) == 15

    writer = SheetsWriter(spreadsheet_id="test_sheet_123", dry_run=True)
    res = writer.ingest_report(normalized)
    assert res.details["total_issues"] > 0
    assert len(HEADERS_ISSUE_REGISTER) == 12
    assert len(HEADERS_URL_INVENTORY) == 7


def test_retry_on_transient_api_error(sample_report):
    """Simulate transient 429 quota error followed by successful retry."""
    normalized = normalize_report(sample_report)

    mock_service = MagicMock()
    mock_values = mock_service.spreadsheets.return_value.values.return_value

    # First call to append raises 429, second call succeeds
    call_count = {"count": 0}

    def append_side_effect(**kwargs):
        call_count["count"] += 1
        mock_req = MagicMock()
        if call_count["count"] == 1:
            mock_req.execute.side_effect = Exception("HTTP 429: RateLimitExceeded")
        else:
            mock_req.execute.return_value = {"updates": {"updatedRows": 1}}
        return mock_req

    mock_values.append.side_effect = append_side_effect
    mock_values.update.return_value.execute.return_value = {"updatedRows": 1}

    writer = SheetsWriter(
        spreadsheet_id="test_sheet_123",
        dry_run=False,
        service=mock_service,
        max_retries=3,
        backoff_factor=0.01,  # fast backoff for tests
    )

    result = writer.ingest_report(normalized)
    assert result.status == "INGESTED"
    assert call_count["count"] >= 2


def test_retry_exhaustion_raises_error(sample_report):
    """Simulate persistent 503 error that exhausts retries and raises an exception."""
    normalized = normalize_report(sample_report)

    mock_service = MagicMock()
    mock_values = mock_service.spreadsheets.return_value.values.return_value

    mock_req = MagicMock()
    mock_req.execute.side_effect = Exception("HTTP 503: Service Unavailable")
    mock_values.append.return_value = mock_req

    writer = SheetsWriter(
        spreadsheet_id="test_sheet_123",
        dry_run=False,
        service=mock_service,
        max_retries=2,
        backoff_factor=0.01,
    )

    with pytest.raises(Exception) as excinfo:
        writer.ingest_report(normalized)
    assert "503" in str(excinfo.value)
