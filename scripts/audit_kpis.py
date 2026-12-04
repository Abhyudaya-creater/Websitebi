"""
Comprehensive KPI and Data Correctness Audit for Klaticrete Live Website BI.
Queries BigQuery source tables and curated views, validating metrics, grains,
timestamps, freshness, and issue counts.
"""

from google.cloud import bigquery
import json
from datetime import datetime, timezone

client = bigquery.Client(project="martech-end-to-end-bi-project")
dataset = "martech-end-to-end-bi-project.klaticrete_website_bi"

def run_query(sql):
    return [dict(row.items()) for row in client.query(sql).result()]

print("=" * 90)
print("1. SERVER TIME & BIGQUERY TIMESTAMP CHECK")
time_res = run_query(f"SELECT CURRENT_TIMESTAMP() as bq_now, CURRENT_DATE() as bq_date")
print(f"  BigQuery CURRENT_TIMESTAMP(): {time_res[0]['bq_now']}")
local_utc = datetime.now(timezone.utc)
print(f"  Python local UTC time:       {local_utc.isoformat()}")

print("\n2. RAW TEST_RUNS AUDIT")
runs = run_query(f"""
    SELECT 
        test_run_id, 
        test_timestamp, 
        TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), test_timestamp, MINUTE) as mins_diff,
        TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), test_timestamp, HOUR) as hours_diff,
        tested_url, 
        run_status, 
        duration_ms, 
        console_error_count, 
        failed_request_count 
    FROM `{dataset}.test_runs`
    ORDER BY test_timestamp DESC
""")
for r in runs:
    is_future = r['mins_diff'] < 0 if r['mins_diff'] is not None else False
    is_synthetic = r['test_run_id'] in ('test_001', 'diag_klaticrete_run_live_002', 'diag_klaticrete_20261015_022206')
    print(f"  Run: {r['test_run_id']:30} | Timestamp: {r['test_timestamp']} | Diff: {r['hours_diff']}h ({r['mins_diff']}m) | Status: {r['run_status']} | Future? {is_future} | Synthetic? {is_synthetic}")

print("\n3. CURATED VIEW: v_website_health_command_center AUDIT")
cmd_center = run_query(f"SELECT * FROM `{dataset}.v_website_health_command_center` ORDER BY test_timestamp DESC")
print(f"  Rows in v_website_health_command_center: {len(cmd_center)}")
for r in cmd_center:
    print(f"  ID: {r['test_run_id']:30} | Time: {r['test_timestamp']} | Freshness: {r['freshness_label']} ({r['hours_since_test']}h) | Health: {r['health_status']} | Latest? {r['is_latest_run']} | Coverage: {r['url_coverage_pct']}% | ActiveIssues: {r['active_issues_count']} (Crit:{r['critical_issues_count']}, High:{r['high_issues_count']}, Med:{r['medium_issues_count']}, Low:{r['low_issues_count']}) | Errors: {r['console_error_count']} | FailedReq: {r['failed_request_count']}")

print("\n4. DEDICATED VIEW: v_latest_website_health (SINGLE ROW / SCORECARD GRAIN)")
latest = run_query(f"SELECT * FROM `{dataset}.v_latest_website_health`")
print(f"  Rows in v_latest_website_health: {len(latest)}")
if latest:
    l = latest[0]
    print(f"  LATEST RUN ID:       {l['test_run_id']}")
    print(f"  LATEST TIMESTAMP:    {l['test_timestamp']} (Label: {l['freshness_label']}, ClampedHours: {l['hours_since_test']})")
    print(f"  HEALTH STATUS:       {l['health_status']}")
    print(f"  ACTIVE ISSUES:       {l['active_issues_count']} (High: {l['high_issues_count']}, Med: {l['medium_issues_count']}, Low: {l['low_issues_count']})")
    print(f"  CONSOLE ERRORS:      {l['console_error_count']}")
    print(f"  FAILED REQUESTS:     {l['failed_request_count']}")
    print(f"  PAGE DURATION:       {l['duration_seconds']}s ({l['duration_ms']}ms)")
    print(f"  URL COVERAGE:        {l['url_coverage_pct']}% ({l['total_tested_urls']}/{l['total_enabled_urls']} enabled URLs)")

print("\n5. CURATED VIEW: v_issues_and_reliability AUDIT")
issues = run_query(f"SELECT * FROM `{dataset}.v_issues_and_reliability` ORDER BY severity_rank, occurrence_count DESC")
print(f"  Rows in v_issues_and_reliability: {len(issues)}")
active_count = sum(1 for i in issues if i['is_active'])
crit_high = sum(1 for i in issues if i['is_active'] and i['severity'] in ('critical', 'high'))
print(f"  Total Issues: {len(issues)} | Active: {active_count} | Critical/High: {crit_high}")
for i in issues:
    print(f"  Key: {i['issue_key']:20} | Sev: {i['severity']:6} (rank {i['severity_rank']}) | Cat: {i['category']:12} | Status: {i['status']:8} | Occurrences: {i['occurrence_count']} | FirstSeen: {i['first_seen_at']} | LastSeen: {i['last_seen_at']}")

print("\n6. URL INVENTORY & COVERAGE AUDIT")
url_inv = run_query(f"SELECT * FROM `{dataset}.v_url_coverage_trends`")
print(f"  Rows in v_url_coverage_trends: {len(url_inv)}")
for u in url_inv:
    print(f"  URL: {u['url']} | Priority: {u['priority']} | Enabled: {u['enabled']} | LastTested: {u['last_tested_at']} | Freshness: {u['freshness_status']} | TotalRuns: {u['total_test_runs_count']}")

print("=" * 90)
