"""Inspect BigQuery dataset tables and records."""
from google.cloud import bigquery

client = bigquery.Client(project="martech-end-to-end-bi-project")
dataset = "martech-end-to-end-bi-project.klaticrete_website_bi"

print("=" * 60)
print("TEST RUNS:")
query_runs = f"SELECT test_run_id, test_timestamp, tested_url, run_status FROM `{dataset}.test_runs` ORDER BY test_timestamp DESC"
for r in client.query(query_runs).result():
    print(f"  ID: {r.test_run_id} | Time: {r.test_timestamp} | URL: {r.tested_url} | Status: {r.run_status}")

print("\nISSUES:")
query_issues = f"SELECT issue_key, title, category, severity, status, occurrence_count, first_seen_at, last_seen_at FROM `{dataset}.issue_register` ORDER BY last_seen_at DESC"
for r in client.query(query_issues).result():
    print(f"  Key: {r.issue_key} | Title: {r.title} | Cat: {r.category} | Sev: {r.severity} | Status: {r.status} | Count: {r.occurrence_count}")

print("\nFINDINGS SUMMARY:")
query_findings = f"SELECT test_run_id, count(*) as count FROM `{dataset}.findings` GROUP BY test_run_id"
for r in client.query(query_findings).result():
    print(f"  Run ID: {r.test_run_id} | Findings Count: {r.count}")

print("\nURL INVENTORY:")
query_urls = f"SELECT * FROM `{dataset}.url_inventory`"
urls = list(client.query(query_urls).result())
print(f"  Total URLs: {len(urls)}")
for r in urls:
    print(f"  URL: {r.url} | Type: {r.page_type} | Priority: {r.priority} | Enabled: {r.enabled}")
print("\nCURATED BIGQUERY VIEWS:")
views = [
    "v_website_health_command_center",
    "v_issues_and_reliability",
    "v_performance_intelligence",
    "v_technical_diagnostics",
    "v_url_coverage_trends",
]
for v in views:
    cnt = list(client.query(f"SELECT count(*) as cnt FROM `{dataset}.{v}`").result())[0].cnt
    print(f"  View: {v:32} | Row Count: {cnt}")
print("=" * 60)
