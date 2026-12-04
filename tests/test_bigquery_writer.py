"""
Tests for BigQueryWriter dry-run and integration with BigQuery.
"""

import json
from pathlib import Path
from unittest.mock import MagicMock
import pytest

from src.bigquery_writer import BigQueryWriter
from src.normalize_report import normalize_report

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
SAMPLE_REPORT_FILE = FIXTURES_DIR / "sample_diagnostic_report.json"


@pytest.fixture
def sample_report():
    with open(SAMPLE_REPORT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def test_bigquery_writer_dry_run(sample_report):
    """Verify BigQuery dry-run returns correct row counts without external calls."""
    normalized = normalize_report(sample_report)
    writer = BigQueryWriter(project_id="test-proj", dataset_id="test_ds", dry_run=True)

    result = writer.ingest_report(normalized)

    assert result.dry_run is True
    assert result.status == "DRY_RUN"
    assert result.test_runs_written == 1
    assert result.findings_written == len(normalized.findings)
    assert result.issues_updated > 0


def test_bigquery_writer_idempotency(sample_report):
    """Verify duplicate test_run_id is safely skipped."""
    normalized = normalize_report(sample_report)
    writer = BigQueryWriter(project_id="test-proj", dataset_id="test_ds", dry_run=True)

    res1 = writer.ingest_report(normalized)
    assert res1.status == "DRY_RUN"

    res2 = writer.ingest_report(normalized)
    assert res2.status == "SKIPPED_DUPLICATE"
    assert res2.test_runs_written == 0
