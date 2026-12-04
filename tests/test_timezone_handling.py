"""
Unit tests for UTC-to-IST timezone handling, serialization, and idempotency.
Validates requirements from Phase 1 through Phase 7 of the timezone policy.
"""

from datetime import datetime, timezone, timedelta, time, date
import pytest

from src.normalize_report import normalize_timestamp, TestRunRecord as NormalizerTestRunRecord
from src.issue_registry import IssueRecord, IssueRegistry

# IST has a fixed UTC offset of +05:30 and does not observe daylight saving time
IST_ZONE = timezone(timedelta(hours=5, minutes=30), name="IST")


def test_utc_to_ist_conversion_morning():
    """Requirement: 2026-10-15 06:00:00 UTC displays as 2026-10-15 11:30:00 IST."""
    utc_dt = datetime(2026, 10, 15, 6, 0, 0, tzinfo=timezone.utc)
    ist_dt = utc_dt.astimezone(IST_ZONE)

    assert ist_dt.year == 2026
    assert ist_dt.month == 10
    assert ist_dt.day == 15
    assert ist_dt.hour == 11
    assert ist_dt.minute == 30
    assert ist_dt.second == 0
    assert ist_dt.strftime("%Y-%m-%d %H:%M:%S") == "2026-10-15 11:30:00"


def test_utc_to_ist_conversion_afternoon():
    """Requirement: 2026-10-15 12:00:00 UTC displays as 2026-10-15 17:30:00 IST."""
    utc_dt = datetime(2026, 10, 15, 12, 0, 0, tzinfo=timezone.utc)
    ist_dt = utc_dt.astimezone(IST_ZONE)

    assert ist_dt.year == 2026
    assert ist_dt.month == 10
    assert ist_dt.day == 15
    assert ist_dt.hour == 17
    assert ist_dt.minute == 30
    assert ist_dt.second == 0
    assert ist_dt.strftime("%Y-%m-%d %H:%M:%S") == "2026-10-15 17:30:00"


def test_midnight_day_boundary_shift():
    """
    Requirement: Event near midnight UTC converts to the correct Indian calendar date.
    e.g. 2026-10-14 20:52:06 UTC is 2026-10-15 02:22:06 IST (Oct 14 UTC -> Oct 15 IST).
    """
    utc_dt = datetime(2026, 10, 14, 20, 52, 6, tzinfo=timezone.utc)
    ist_dt = utc_dt.astimezone(IST_ZONE)

    assert ist_dt.date() == date(2026, 10, 15)
    assert ist_dt.time() == time(2, 22, 6)
    assert ist_dt.strftime("%Y-%m-%d %H:%M:%S IST") == "2026-10-15 02:22:06 IST"


def test_repeated_conversion_idempotency():
    """Requirement: Repeated conversion does not shift the time a second time."""
    utc_dt = datetime(2026, 10, 15, 6, 0, 0, tzinfo=timezone.utc)
    ist_dt1 = utc_dt.astimezone(IST_ZONE)
    # Re-applying astimezone to an already-IST datetime must be an exact no-op
    ist_dt2 = ist_dt1.astimezone(IST_ZONE)

    assert ist_dt1 == ist_dt2
    assert ist_dt2.hour == 11
    assert ist_dt2.minute == 30


def test_ist_input_round_trip_normalization():
    """
    Requirement: Timestamp with explicit IST offset (+05:30) normalizes to canonical UTC
    and preserves the original instant.
    """
    ist_iso_input = "2026-10-15T11:30:00+05:30"
    utc_iso, provenance = normalize_timestamp(ist_iso_input)

    assert utc_iso == "2026-10-15T06:00:00Z"
    assert "tz='UTC+05:30'" in provenance or "+05:30" in provenance

    # Read back and convert back to IST
    parsed_utc = datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
    converted_ist = parsed_utc.astimezone(IST_ZONE)
    assert converted_ist.strftime("%Y-%m-%dT%H:%M:%S") == "2026-10-15T11:30:00"


def test_naive_timestamp_provenance():
    """Requirement: Timezone-naive timestamp is normalized to UTC and provenance is recorded."""
    naive_iso_input = "2026-10-15T06:00:00"
    utc_iso, provenance = normalize_timestamp(naive_iso_input)

    assert utc_iso == "2026-10-15T06:00:00Z"
    assert "assumed_utc" in provenance


def test_no_double_conversion_or_z_suffix_corruption():
    """Requirement: Never append 'Z' to an IST local timestamp string."""
    ist_dt = datetime(2026, 10, 15, 11, 30, 0, tzinfo=IST_ZONE)
    # A formatted IST string must NOT end with Z
    ist_formatted = ist_dt.strftime("%Y-%m-%d %H:%M:%S IST")
    assert not ist_formatted.endswith("Z")
    assert "IST" in ist_formatted

    # Canonical UTC string must end with Z
    utc_dt = ist_dt.astimezone(timezone.utc)
    utc_iso = utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert utc_iso.endswith("Z")


def test_testrun_serialization_preserves_instant():
    """Requirement: TestRunRecord serialization and deserialization preserves the instant."""
    utc_str = "2026-10-15T06:18:26Z"
    record = NormalizerTestRunRecord(
        test_run_id="diag_live_pw_20261015_061826",
        test_timestamp=utc_str,
        tested_url="https://myklaticrete.com/",
        final_url="https://myklaticrete.com/",
        page_title="MYK LATICRETE",
        browser_version="Chrome/124.0",
        viewport_width=1280,
        viewport_height=800,
        device_profile="desktop",
        run_status="SUCCESS",
        duration_ms=2162.1,
        console_error_count=0,
        failed_request_count=0,
        report_version="1.0.0",
    )

    row = record.to_row()
    assert row[0] == "diag_live_pw_20261015_061826"
    assert row[1] == "2026-10-15T06:18:26Z"

    # Deserialize and convert to IST
    dt = datetime.fromisoformat(row[1].replace("Z", "+00:00"))
    ist_dt = dt.astimezone(IST_ZONE)
    assert ist_dt.strftime("%Y-%m-%d %H:%M:%S IST") == "2026-10-15 11:48:26 IST"
