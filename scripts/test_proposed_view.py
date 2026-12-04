"""
Dry-run test for proposed dedicated view v_test_runs_ist.
"""
from google.cloud import bigquery

PROJECT_ID = "martech-end-to-end-bi-project"
DATASET_ID = "klaticrete_website_bi"
DATASET_REF = f"{PROJECT_ID}.{DATASET_ID}"

client = bigquery.Client(project=PROJECT_ID)

query = f"""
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
  -- Add explicit IST reporting fields
  DATETIME(r.test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,
  DATE(r.test_timestamp, 'Asia/Kolkata') AS test_date_ist,
  TIME(r.test_timestamp, 'Asia/Kolkata') AS test_time_ist,
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', r.test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist,
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `{DATASET_REF}.test_runs` r
"""

job = client.query(query, job_config=bigquery.QueryJobConfig(dry_run=True))
print("Dry run valid! Bytes processed:", job.total_bytes_processed)

# Also test sample read
sample = list(client.query(query + " ORDER BY r.test_timestamp DESC LIMIT 1").result())[0]
print("Sample row:")
print("  Run ID:       ", sample.test_run_id)
print("  UTC Timestamp:", sample.test_timestamp)
print("  IST Formatted:", sample.test_timestamp_formatted_ist)
