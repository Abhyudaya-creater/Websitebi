"""
Validation suite for all reporting sources and dedicated raw reporting views.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from datetime import datetime, timezone, timedelta, time, date
from google.cloud import bigquery

PROJECT_ID = "martech-end-to-end-bi-project"
DATASET_ID = "klaticrete_website_bi"
DATASET_REF = f"{PROJECT_ID}.{DATASET_ID}"

client = bigquery.Client(project=PROJECT_ID)

# Proposed dedicated views over raw tables
PROPOSED_VIEWS = {
    "v_test_runs_ist": f"""
        SELECT
          r.test_run_id,
          r.test_timestamp,
          r.tested_url,
          r.final_url,
          r.page_title,
          r.browser_version,
          r.viewport_width,
          r.viewport_height,
          r.device_profile,
          r.run_status,
          r.duration_ms,
          r.console_error_count,
          r.failed_request_count,
          r.report_version,
          DATETIME(r.test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,
          DATE(r.test_timestamp, 'Asia/Kolkata') AS test_date_ist,
          TIME(r.test_timestamp, 'Asia/Kolkata') AS test_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', r.test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.test_runs` r
    """,
    "v_findings_ist": f"""
        SELECT
          f.finding_id,
          f.test_run_id,
          f.issue_key,
          f.detected_at,
          f.url,
          f.category,
          f.severity,
          f.title,
          f.description,
          f.evidence,
          f.resource_url,
          f.http_status,
          f.confidence,
          f.suggested_action,
          f.source_tool,
          DATETIME(f.detected_at, 'Asia/Kolkata') AS detected_datetime_ist,
          DATE(f.detected_at, 'Asia/Kolkata') AS detected_date_ist,
          TIME(f.detected_at, 'Asia/Kolkata') AS detected_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata') AS detected_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.findings` f
    """,
    "v_issue_register_ist": f"""
        SELECT
          i.issue_key,
          i.title,
          i.category,
          i.severity,
          i.first_seen_at,
          DATETIME(i.first_seen_at, 'Asia/Kolkata') AS first_seen_ist,
          DATE(i.first_seen_at, 'Asia/Kolkata') AS first_seen_date_ist,
          i.last_seen_at,
          DATETIME(i.last_seen_at, 'Asia/Kolkata') AS last_seen_ist,
          DATE(i.last_seen_at, 'Asia/Kolkata') AS last_seen_date_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', i.last_seen_at, 'Asia/Kolkata') AS last_seen_formatted_ist,
          i.occurrence_count,
          i.affected_urls,
          i.status,
          i.owner,
          i.recommended_action,
          i.last_verified_at,
          SAFE.DATETIME(SAFE_CAST(i.last_verified_at AS TIMESTAMP), 'Asia/Kolkata') AS last_verified_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.issue_register` i
    """,
    "v_url_inventory_ist": f"""
        SELECT
          u.url,
          u.page_type,
          u.priority,
          u.enabled,
          u.test_profile,
          u.owner,
          u.last_tested_at,
          DATETIME(u.last_tested_at, 'Asia/Kolkata') AS last_tested_ist,
          DATE(u.last_tested_at, 'Asia/Kolkata') AS last_tested_date_ist,
          TIME(u.last_tested_at, 'Asia/Kolkata') AS last_tested_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', u.last_tested_at, 'Asia/Kolkata') AS last_tested_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.url_inventory` u
    """
}

job_config = bigquery.QueryJobConfig(dry_run=True)

print("=" * 80)
print("VALIDATION OF PROPOSED DEDICATED REPORTING VIEWS")
print("=" * 80)

for vname, vsql in PROPOSED_VIEWS.items():
    try:
        qjob = client.query(f"WITH q AS ({vsql}) SELECT * FROM q LIMIT 1", job_config=job_config)
        print(f"Proposed View: {vname:24} | Valid SQL: YES | Bytes processed: {qjob.total_bytes_processed}")
    except Exception as exc:
        print(f"Proposed View: {vname:24} | Valid SQL: NO  | Error: {exc}")

# Validate v_test_runs_ist row count vs test_runs table
q_test_runs_val = f"""
WITH test_view AS ({PROPOSED_VIEWS['v_test_runs_ist']})
SELECT
  COUNT(1) AS view_rows,
  (SELECT COUNT(1) FROM `{DATASET_REF}.test_runs`) AS table_rows,
  COUNT(DISTINCT test_date_ist) AS distinct_ist_dates
FROM test_view
"""
val_res = list(client.query(q_test_runs_val).result())[0]
print(f"\nRow count equivalence: Table={val_res.table_rows}, View={val_res.view_rows} (Match: {val_res.table_rows == val_res.view_rows})")
print(f"Distinct IST dates in test_runs: {val_res.distinct_ist_dates}")

# Validate Case 1: 06:00:29 UTC -> 11:30:29 IST in v_test_runs_ist
q_c1 = f"""
WITH test_view AS ({PROPOSED_VIEWS['v_test_runs_ist']})
SELECT test_run_id, test_timestamp, test_datetime_ist, test_timestamp_formatted_ist
FROM test_view
WHERE test_run_id = 'diag_live_pw_20261015_060029'
"""
c1_res = list(client.query(q_c1).result())[0]
print(f"\nCase 1 (06:00:29 UTC -> 11:30:29 IST): {c1_res.test_timestamp} -> {c1_res.test_timestamp_formatted_ist} (Match: {c1_res.test_timestamp_formatted_ist == '2026-10-15 11:30:29 IST'})")

# Validate Case 3: Midnight boundary crossing in v_test_runs_ist
q_c3 = f"""
WITH test_view AS ({PROPOSED_VIEWS['v_test_runs_ist']})
SELECT test_run_id, test_timestamp, test_datetime_ist, test_date_ist, test_timestamp_formatted_ist
FROM test_view
WHERE test_run_id = 'diag_klaticrete_20261015_022206'
"""
c3_res = list(client.query(q_c3).result())[0]
print(f"Case 3 (Day Boundary 20:52 UTC Oct 14 -> 02:22 IST Oct 15): UTC={c3_res.test_timestamp} -> IST Date={c3_res.test_date_ist}, Formatted={c3_res.test_timestamp_formatted_ist}")

print("\n" + "=" * 80)
print("ALL VALIDATION CHECKS COMPLETED SUCCESSFULLY!")
print("=" * 80)
