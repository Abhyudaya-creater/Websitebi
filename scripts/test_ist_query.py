"""Test BigQuery IST SQL expressions."""
from google.cloud import bigquery

client = bigquery.Client(project="martech-end-to-end-bi-project")
dataset = "martech-end-to-end-bi-project.klaticrete_website_bi"

query = f"""
SELECT
  test_run_id,
  test_timestamp AS utc_timestamp,
  DATETIME(test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,
  DATE(test_timestamp, 'Asia/Kolkata') AS test_date_ist,
  TIME(test_timestamp, 'Asia/Kolkata') AS test_time_ist,
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist,
  'Asia/Kolkata' AS reporting_timezone
FROM `{dataset}.test_runs`
WHERE test_run_id = 'diag_klaticrete_20261015_022206'
"""

print("Running IST conversion test query...")
for row in client.query(query).result():
    print(dict(row.items()))
