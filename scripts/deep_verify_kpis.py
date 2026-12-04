"""
Deep verification of BigQuery tables, rows, columns, and metric grain calculations.
"""
from google.cloud import bigquery
import json

client = bigquery.Client(project="martech-end-to-end-bi-project")
dataset = "martech-end-to-end-bi-project.klaticrete_website_bi"

def query(sql):
    return [dict(row.items()) for row in client.query(sql).result()]

print("=== TABLE ROW COUNTS ===")
tables = ["test_runs", "findings", "issue_register", "url_inventory"]
for t in tables:
    res = query(f"SELECT COUNT(*) as cnt FROM `{dataset}.{t}`")
    print(f"Table {t}: {res[0]['cnt']} rows")

print("\n=== TEST RUNS (ALL ROWS) ===")
runs = query(f"SELECT * FROM `{dataset}.test_runs` ORDER BY test_timestamp DESC")
for r in runs:
    print(json.dumps(r, default=str, indent=2))

print("\n=== FINDINGS BREAKDOWN BY CATEGORY & SEVERITY ===")
findings_breakdown = query(f"""
    SELECT 
        test_run_id,
        category,
        severity,
        COUNT(*) as count
    FROM `{dataset}.findings`
    GROUP BY test_run_id, category, severity
    ORDER BY test_run_id, category, severity
""")
for f in findings_breakdown:
    print(f)

print("\n=== ISSUE REGISTER (DEDUPLICATED) ===")
issues = query(f"SELECT * FROM `{dataset}.issue_register`")
for i in issues:
    print(json.dumps(i, default=str, indent=2))

print("\n=== URL INVENTORY ===")
urls = query(f"SELECT * FROM `{dataset}.url_inventory`")
for u in urls:
    print(json.dumps(u, default=str, indent=2))
