"""
Backup existing production view definitions from BigQuery before deployment.
"""
import json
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

backup_data = {}

for v in views:
    table = client.get_table(f"{DATASET_REF}.{v}")
    backup_data[v] = {
        "view_name": v,
        "table_id": table.table_id,
        "view_query": table.view_query,
        "schema": [{"name": f.name, "field_type": f.field_type, "mode": f.mode} for f in table.schema],
    }
    print(f"Backed up production view: {v} (schema cols: {len(table.schema)})")

with open("reports/backup_views_before_ist_deployment.json", "w", encoding="utf-8") as f:
    json.dump(backup_data, f, indent=2)

print("\nBackup successfully saved to reports/backup_views_before_ist_deployment.json")
