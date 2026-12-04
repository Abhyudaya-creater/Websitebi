"""
Seed URL Inventory in BigQuery with core key section URLs for myklaticrete.com,
curing the misleading 100% coverage issue while preserving existing test records.
"""
from google.cloud import bigquery
import json

client = bigquery.Client(project="martech-end-to-end-bi-project")
dataset = "martech-end-to-end-bi-project.klaticrete_website_bi"
table_ref = f"{dataset}.url_inventory"

# Fetch existing last_tested_at for homepage to preserve historical state
existing_rows = [dict(r.items()) for r in client.query(f"SELECT * FROM `{table_ref}` WHERE url = 'https://myklaticrete.com/'").result()]
homepage_tested_at = existing_rows[0].get("last_tested_at") if existing_rows else None
if homepage_tested_at is not None:
    homepage_tested_at = homepage_tested_at.isoformat()

urls = [
    {
        "url": "https://myklaticrete.com/",
        "page_type": "homepage",
        "priority": "P0",
        "enabled": True,
        "test_profile": "desktop",
        "owner": "WebOps",
        "last_tested_at": homepage_tested_at,
    },
    {
        "url": "https://myklaticrete.com/product-category/tile-adhesive/",
        "page_type": "category_tile_adhesive",
        "priority": "P1",
        "enabled": True,
        "test_profile": "desktop",
        "owner": "WebOps",
        "last_tested_at": None,
    },
    {
        "url": "https://myklaticrete.com/product-category/tile-grout/",
        "page_type": "category_tile_grout",
        "priority": "P1",
        "enabled": True,
        "test_profile": "desktop",
        "owner": "WebOps",
        "last_tested_at": None,
    },
    {
        "url": "https://myklaticrete.com/locate-dealer/",
        "page_type": "dealer_locator",
        "priority": "P1",
        "enabled": True,
        "test_profile": "desktop",
        "owner": "WebOps",
        "last_tested_at": None,
    },
    {
        "url": "https://myklaticrete.com/contact-us/",
        "page_type": "contact_us",
        "priority": "P2",
        "enabled": True,
        "test_profile": "desktop",
        "owner": "WebOps",
        "last_tested_at": None,
    },
]

job_config = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
job = client.load_table_from_json(urls, table_ref, job_config=job_config)
job.result()

print(f"Successfully loaded {len(urls)} URLs into {table_ref}.")
