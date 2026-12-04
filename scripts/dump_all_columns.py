"""
Complete column inventory across all tables and views in klaticrete_website_bi.
"""
from google.cloud import bigquery

PROJECT_ID = "martech-end-to-end-bi-project"
DATASET_ID = "klaticrete_website_bi"
DATASET_REF = f"{PROJECT_ID}.{DATASET_ID}"

client = bigquery.Client(project=PROJECT_ID)

tables = list(client.list_tables(DATASET_REF))
print(f"Total tables/views found in {DATASET_REF}: {len(tables)}\n")

for t in sorted(tables, key=lambda x: (x.table_type, x.table_id)):
    table_obj = client.get_table(f"{DATASET_REF}.{t.table_id}")
    print("=" * 80)
    print(f"{table_obj.table_type}: `{DATASET_REF}.{table_obj.table_id}`")
    print(f"Row count: {table_obj.num_rows if table_obj.num_rows is not None else 'N/A (View)'} | Total columns: {len(table_obj.schema)}")
    print("-" * 80)
    for idx, f in enumerate(table_obj.schema, 1):
        print(f"  {idx:2}. {f.name:32} | Type: {f.field_type:10} | Mode: {f.mode}")
    print()
