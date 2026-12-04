"""
Unit tests for IssueRegistry lifecycle, repeated observations, idempotency,
URL inventory, and explicit resolution logic.
"""

import json
from pathlib import Path
import pytest

from src.issue_registry import IssueRecord, IssueRegistry, URLInventoryRecord
from src.normalize_report import normalize_report

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
SAMPLE_REPORT_FILE = FIXTURES_DIR / "sample_diagnostic_report.json"


@pytest.fixture
def sample_report():
    with open(SAMPLE_REPORT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def test_issue_registry_initial_ingestion(sample_report):
    """Initial ingestion should populate the registry with new issues having occurrence_count=1."""
    normalized = normalize_report(sample_report)
    registry = IssueRegistry()
    updated = registry.process_normalized_report(normalized)

    assert len(updated) > 0
    all_issues = registry.get_all_issues()
    assert len(all_issues) == len(updated)

    # Check the JavaScript issue
    js_issues = [i for i in all_issues if i.category == "javascript"]
    assert len(js_issues) == 1
    assert js_issues[0].occurrence_count == 1
    assert js_issues[0].status == "open"
    assert js_issues[0].first_seen_at == "2026-10-14T20:52:06Z"
    assert js_issues[0].last_seen_at == "2026-10-14T20:52:06Z"
    assert "https://myklaticrete.com/" in js_issues[0].affected_urls


def test_repeated_issue_observations(sample_report):
    """
    Subsequent runs observing the same issue should increment occurrence_count,
    preserve first_seen_at, advance last_seen_at, and merge affected URLs.
    """
    normalized1 = normalize_report(sample_report)

    # Simulate a second run 2 hours later on a product page
    report2_dict = dict(sample_report)
    report2_dict["test_run_id"] = "diag_klaticrete_run_002"
    report2_dict["final_url"] = "https://myklaticrete.com/product/tile-adhesive/"
    report2_dict["test_timestamp"] = "2026-10-15T04:22:06+05:30"  # 2 hours later
    normalized2 = normalize_report(report2_dict)

    registry = IssueRegistry()
    registry.process_normalized_report(normalized1)
    registry.process_normalized_report(normalized2)

    all_issues = registry.get_all_issues()
    js_issues = [i for i in all_issues if i.category == "javascript"]
    assert len(js_issues) == 1
    issue = js_issues[0]

    assert issue.occurrence_count == 2
    assert issue.first_seen_at == "2026-10-14T20:52:06Z"
    assert issue.last_seen_at == "2026-10-14T22:52:06Z"
    assert "https://myklaticrete.com/" in issue.affected_urls
    assert "https://myklaticrete.com/product/tile-adhesive/" in issue.affected_urls


def test_duplicate_run_idempotency(sample_report):
    """Re-processing the exact same test_run_id must not increment occurrence count."""
    normalized = normalize_report(sample_report)
    registry = IssueRegistry()

    registry.process_normalized_report(normalized)
    initial_count = {i.issue_key: i.occurrence_count for i in registry.get_all_issues()}

    # Re-process same normalized report
    registry.process_normalized_report(normalized)
    second_count = {i.issue_key: i.occurrence_count for i in registry.get_all_issues()}

    assert initial_count == second_count


def test_issue_never_resolved_merely_by_absence(sample_report):
    """
    An issue must NEVER be marked resolved simply because a subsequent run
    did not observe it (e.g. clean run or different page).
    """
    normalized_with_issue = normalize_report(sample_report)

    clean_report = {
        "test_run_id": "diag_clean_run_003",
        "tested_url": "https://myklaticrete.com/about-us/",
        "final_url": "https://myklaticrete.com/about-us/",
        "page_title": "About Us",
        "test_timestamp": "2026-10-15T06:00:00Z",
        "console_errors": [],
        "failed_requests": [],
    }
    normalized_clean = normalize_report(clean_report)

    registry = IssueRegistry()
    registry.process_normalized_report(normalized_with_issue)

    # Check status is open
    js_issues = [i for i in registry.get_all_issues() if i.category == "javascript"]
    assert js_issues[0].status == "open"

    # Ingest clean run
    registry.process_normalized_report(normalized_clean)

    # Issue must still exist and remain OPEN
    js_issues_after = [i for i in registry.get_all_issues() if i.category == "javascript"]
    assert len(js_issues_after) == 1
    assert js_issues_after[0].status == "open"
    assert js_issues_after[0].last_verified_at == ""


def test_explicit_resolution_and_reopening(sample_report):
    """
    Test explicit manual or automated resolution, followed by reopening
    if the same issue is observed in a future run.
    """
    normalized1 = normalize_report(sample_report)
    registry = IssueRegistry()
    registry.process_normalized_report(normalized1)

    issue_key = [i for i in registry.get_all_issues() if i.category == "javascript"][0].issue_key

    # Explicit resolution
    resolved = registry.resolve_issue(
        issue_key=issue_key,
        resolution_note="Fix deployed in child theme release v2.1",
        verified_at="2026-10-16T10:00:00Z",
        verifier="engineer_qa",
    )
    assert resolved.status == "resolved"
    assert resolved.last_verified_at == "2026-10-16T10:00:00Z"
    assert "Fix deployed in child theme" in resolved.recommended_action

    # Later run observes the issue again -> MUST BE REOPENED
    report3_dict = dict(sample_report)
    report3_dict["test_run_id"] = "diag_regressed_run_004"
    report3_dict["test_timestamp"] = "2026-10-17T12:00:00Z"
    normalized_regression = normalize_report(report3_dict)

    registry.process_normalized_report(normalized_regression)
    reopened_issue = registry.issues[issue_key]
    assert reopened_issue.status == "reopened"
    assert reopened_issue.occurrence_count == 2
    assert reopened_issue.last_seen_at == "2026-10-17T12:00:00Z"


def test_url_inventory_model():
    """Verify URL Inventory record serialization and loading."""
    rec = URLInventoryRecord(
        url="https://myklaticrete.com/",
        page_type="homepage",
        priority="P0",
        enabled=True,
        test_profile="desktop",
        owner="WebOps",
        last_tested_at="2026-10-15T02:22:06Z",
    )
    row = rec.to_row()
    assert row == [
        "https://myklaticrete.com/",
        "homepage",
        "P0",
        "TRUE",
        "desktop",
        "WebOps",
        "2026-10-15T02:22:06Z",
    ]

    loaded = URLInventoryRecord.from_row(row)
    assert loaded.url == rec.url
    assert loaded.enabled is True
    assert loaded.priority == "P0"
