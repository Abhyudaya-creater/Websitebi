"""
Deploy and verify dedicated reporting view v_test_runs_ist in BigQuery.
"""
import json
import logging
from google.cloud import bigquery
from google.cloud.exceptions import NotFound

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("deploy_v_test_runs_ist")

PROJECT_ID = "martech-end-to-end-bi-project"
DATASET_ID = "klaticrete_website_bi"
DATASET_REF = f"{PROJECT_ID}.{DATASET_ID}"
VIEW_NAME = "v_test_runs_ist"
VIEW_REF = f"{DATASET_REF}.{VIEW_NAME}"
TABLE_REF = f"{DATASET_REF}.test_runs"

client = bigquery.Client(project=PROJECT_ID)

# 1. Recheck production source table
logger.info(f"Checking source table `{TABLE_REF}`...")
src_table = client.get_table(TABLE_REF)
src_row_count = src_table.num_rows
src_schema_cols = [f.name for f in src_table.schema]
logger.info(f"Source table `{TABLE_REF}` has {src_row_count} rows and {len(src_schema_cols)} columns: {src_schema_cols}")

# 2. Check target view before deployment
try:
    existing_view = client.get_table(VIEW_REF)
    logger.info(f"Target view `{VIEW_REF}` already exists. Will replace via DDL.")
except NotFound:
    logger.info(f"Target view `{VIEW_REF}` does not exist yet. Will create new.")

# 3. Prepared SQL
VIEW_SQL = f"""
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
  -- Additive IST reporting fields
  DATETIME(r.test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,
  DATE(r.test_timestamp, 'Asia/Kolkata') AS test_date_ist,
  TIME(r.test_timestamp, 'Asia/Kolkata') AS test_time_ist,
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', r.test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist,
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `{TABLE_REF}` r
"""

DDL = f"CREATE OR REPLACE VIEW `{VIEW_REF}` AS\n{VIEW_SQL}"

# 4. Dry Run Validation
logger.info("Running dry-run validation on view query...")
job_config = bigquery.QueryJobConfig(dry_run=True)
dry_run_job = client.query(f"WITH q AS ({VIEW_SQL}) SELECT * FROM q LIMIT 1", job_config=job_config)
logger.info(f"Dry run passed! Total bytes to process: {dry_run_job.total_bytes_processed}")

# 5. Execute DDL
logger.info(f"Deploying view `{VIEW_REF}`...")
ddl_job = client.query(DDL)
ddl_job.result()
logger.info(f"Successfully deployed view `{VIEW_REF}`.")

# 6. Verify Deployed View
deployed_table = client.get_table(VIEW_REF)
dep_cols = [f.name for f in deployed_table.schema]
logger.info(f"Deployed view schema has {len(dep_cols)} columns:")
for idx, col in enumerate(dep_cols, 1):
    logger.info(f"  {idx:2}. {col}")

# Check row count
cnt = list(client.query(f"SELECT COUNT(1) AS cnt FROM `{VIEW_REF}`").result())[0].cnt
logger.info(f"Deployed view row count: {cnt} (Expected source match: {src_row_count})")
assert cnt == src_row_count, f"Row count mismatch! Table={src_row_count}, View={cnt}"

# Check sample rows
logger.info("\n--- Verification Queries ---")

# A. Latest Run
q_latest = f"SELECT test_run_id, test_timestamp, test_datetime_ist, test_timestamp_formatted_ist FROM `{VIEW_REF}` ORDER BY test_timestamp DESC LIMIT 1"
latest_row = list(client.query(q_latest).result())[0]
logger.info(f"Latest Run: ID={latest_row.test_run_id} | UTC={latest_row.test_timestamp} | IST={latest_row.test_timestamp_formatted_ist}")

# B. 06:00 UTC Scheduled Run
q_sched = f"SELECT test_run_id, test_timestamp, test_datetime_ist, test_timestamp_formatted_ist FROM `{VIEW_REF}` WHERE test_run_id = 'diag_live_pw_20261015_060029'"
sched_row = list(client.query(q_sched).result())[0]
logger.info(f"06:00 Scheduled Run: ID={sched_row.test_run_id} | UTC={sched_row.test_timestamp} | IST={sched_row.test_timestamp_formatted_ist}")
assert sched_row.test_timestamp_formatted_ist == "2026-10-15 11:30:29 IST", "06:00 conversion failed!"

# C. Midnight Boundary Crossing
q_boundary = f"SELECT test_run_id, test_timestamp, test_datetime_ist, test_date_ist, test_timestamp_formatted_ist FROM `{VIEW_REF}` WHERE test_run_id = 'diag_klaticrete_20261015_022206'"
bound_row = list(client.query(q_boundary).result())[0]
logger.info(f"Midnight Crossing Run: ID={bound_row.test_run_id} | UTC={bound_row.test_timestamp} (Oct 14) | IST Date={bound_row.test_date_ist} (Oct 15) | IST={bound_row.test_timestamp_formatted_ist}")
assert str(bound_row.test_date_ist) == "2026-10-15", "Day boundary shift failed!"

logger.info("\nALL DEPLOYMENT AND VERIFICATION STEPS COMPLETED WITH 100% SUCCESS!")
