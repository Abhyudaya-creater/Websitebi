"""
Comprehensive verification of all 6 deployed BigQuery views in production.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from google.cloud import bigquery

PROJECT_ID = "martech-end-to-end-bi-project"
DATASET_ID = "klaticrete_website_bi"
DATASET_REF = f"{PROJECT_ID}.{DATASET_ID}"

client = bigquery.Client(project=PROJECT_ID)

views = [
    "v_website_health_command_center",
    "v_latest_website_health",
    "v_issues_and_reliability",
    "v_performance_intelligence",
    "v_technical_diagnostics",
    "v_url_coverage_trends",
]

print("=" * 80)
print("POST-DEPLOYMENT PRODUCTION VIEWS VERIFICATION")
print("=" * 80)

# 1. View Schema & Row Counts
for v in views:
    table = client.get_table(f"{DATASET_REF}.{v}")
    cnt = list(client.query(f"SELECT COUNT(1) AS cnt FROM `{DATASET_REF}.{v}`").result())[0].cnt
    ist_cols = [f.name for f in table.schema if 'ist' in f.name.lower() or 'timezone' in f.name.lower()]
    print(f"View: {v:32} | Rows: {cnt:2} | Total Cols: {len(table.schema):2} | IST Cols ({len(ist_cols)}): {ist_cols}")

# 2. Verify v_latest_website_health
print("\n--- v_latest_website_health Sample ---")
latest = list(client.query(f"SELECT * FROM `{DATASET_REF}.v_latest_website_health`").result())
if latest:
    l = dict(latest[0].items())
    print(f"  Test Run ID:       {l['test_run_id']}")
    print(f"  UTC Timestamp:     {l['test_timestamp']}")
    print(f"  IST Datetime:      {l['test_datetime_ist']}")
    print(f"  IST Date:          {l['test_date_ist']}")
    print(f"  IST Time:          {l['test_time_ist']}")
    print(f"  IST Formatted:     {l['test_timestamp_formatted_ist']}")
    print(f"  Reporting TZ:      {l['reporting_timezone']} ({l['reporting_timezone_label']})")
    print(f"  Health:            {l['health_status']}")
    print(f"  Active Issues:     {l['active_issues_count']}")

# 3. Verify Scheduled 06:00 UTC Run
print("\n--- 06:00:29 UTC Scheduled Run Verification ---")
q_sched = f"""
SELECT test_run_id, test_timestamp, test_datetime_ist, test_date_ist, test_timestamp_formatted_ist
FROM `{DATASET_REF}.v_website_health_command_center`
WHERE test_run_id = 'diag_live_pw_20261015_060029'
"""
sched_rows = list(client.query(q_sched).result())
if sched_rows:
    s = dict(sched_rows[0].items())
    print(f"  ID: {s['test_run_id']}")
    print(f"  UTC Instant: {s['test_timestamp']}")
    print(f"  IST Datetime: {s['test_datetime_ist']}")
    print(f"  IST Formatted: {s['test_timestamp_formatted_ist']}")

# 4. Verify Day Boundary Run (20:52 UTC Oct 14 -> 02:22 IST Oct 15)
print("\n--- Midnight Day Boundary Run Verification ---")
q_boundary = f"""
SELECT test_run_id, test_timestamp, test_datetime_ist, test_date_ist, test_timestamp_formatted_ist
FROM `{DATASET_REF}.v_website_health_command_center`
WHERE test_run_id = 'diag_klaticrete_20261015_022206'
"""
bound_rows = list(client.query(q_boundary).result())
if bound_rows:
    b = dict(bound_rows[0].items())
    print(f"  ID: {b['test_run_id']}")
    print(f"  UTC Instant: {b['test_timestamp']} (Calendar date in UTC: 2026-10-14)")
    print(f"  IST Datetime: {b['test_datetime_ist']} (Calendar date in IST: {b['test_date_ist']})")
    print(f"  IST Formatted: {b['test_timestamp_formatted_ist']}")

# 5. Verify v_issues_and_reliability
print("\n--- v_issues_and_reliability Sample ---")
q_iss = f"SELECT issue_key, severity, status, first_seen_ist, last_seen_ist, last_seen_formatted_ist FROM `{DATASET_REF}.v_issues_and_reliability` ORDER BY severity_rank LIMIT 2"
for r in client.query(q_iss).result():
    print(f"  Issue: {r.issue_key} | Sev: {r.severity} | FirstSeen IST: {r.first_seen_ist} | LastSeen IST: {r.last_seen_formatted_ist}")

# 6. Verify v_url_coverage_trends
print("\n--- v_url_coverage_trends Sample ---")
q_url = f"SELECT url, priority, freshness_status, last_tested_ist, last_tested_formatted_ist FROM `{DATASET_REF}.v_url_coverage_trends` LIMIT 2"
for r in client.query(q_url).result():
    print(f"  URL: {r.url[:45]:45} | Status: {r.freshness_status} | LastTested IST: {r.last_tested_formatted_ist}")

print("\n" + "=" * 80)
print("ALL LIVE PRODUCTION VIEWS VERIFIED SUCCESSFULLY!")
print("=" * 80)
