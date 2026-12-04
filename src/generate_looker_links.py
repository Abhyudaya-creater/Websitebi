"""
Generate Looker Studio Linking API URLs for Klaticrete Live Website BI.

Creates direct creation links pre-configured with the native BigQuery connector
pointing to the verified 'klaticrete_website_bi' views in 'martech-end-to-end-bi-project'.
Also supports fallback Google Sheets connector links.
"""

from __future__ import annotations

import os
from urllib.parse import urlencode

from dotenv import load_dotenv

load_dotenv()

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "martech-end-to-end-bi-project").strip()
DATASET_ID = os.getenv("BQ_DATASET_ID", "klaticrete_website_bi").strip()
SPREADSHEET_ID = os.getenv("GOOGLE_SHEET_ID", "").strip()


def build_bigquery_looker_url(
    report_name: str = "Klaticrete Live Website BI",
    project_id: str = PROJECT_ID,
    dataset_id: str = DATASET_ID,
    table_id: str = "v_website_health_command_center",
) -> str:
    """Construct Looker Studio Linking API URL for a BigQuery table or view."""
    base_url = "https://lookerstudio.google.com/reporting/create"
    params = {
        "r.reportName": report_name,
        "ds.ds0.connector": "bigQuery",
        "ds.ds0.projectId": project_id,
        "ds.ds0.datasetId": dataset_id,
        "ds.ds0.tableId": table_id,
        "ds.ds0.type": "TABLE",
    }
    return f"{base_url}?{urlencode(params)}"


def build_sheets_looker_url(
    report_name: str = "Klaticrete Live Website BI (Sheets)",
    spreadsheet_id: str = SPREADSHEET_ID,
    worksheet_name: str = "Test_Runs",
) -> str:
    """Construct Looker Studio Linking API URL for Google Sheets."""
    base_url = "https://lookerstudio.google.com/reporting/create"
    params = {
        "r.reportName": report_name,
        "ds.ds0.connector": "googleSheets",
        "ds.ds0.spreadsheetId": spreadsheet_id,
        "ds.ds0.worksheetName": worksheet_name,
    }
    return f"{base_url}?{urlencode(params)}"


def get_all_bigquery_links() -> dict[str, str]:
    """Return Linking API URLs for all 5 verified curated views."""
    return {
        "Page 1: Website Health Command Center": build_bigquery_looker_url(
            "Klaticrete Live Website BI", table_id="v_website_health_command_center"
        ),
        "Page 2: Issues & Reliability": build_bigquery_looker_url(
            "Klaticrete Live Website BI — Issues & Reliability", table_id="v_issues_and_reliability"
        ),
        "Page 3: Performance Intelligence": build_bigquery_looker_url(
            "Klaticrete Live Website BI — Performance Intelligence", table_id="v_performance_intelligence"
        ),
        "Page 4: Technical Diagnostics": build_bigquery_looker_url(
            "Klaticrete Live Website BI — Technical Diagnostics", table_id="v_technical_diagnostics"
        ),
        "Page 5: URL Coverage & Trends": build_bigquery_looker_url(
            "Klaticrete Live Website BI — URL Coverage & Trends", table_id="v_url_coverage_trends"
        ),
    }


if __name__ == "__main__":
    print("=" * 70)
    print("LOOKER STUDIO NATIVE BIGQUERY DIRECT CONNECT LINKS")
    print(f"GCP Project: {PROJECT_ID}")
    print(f"Dataset:     {DATASET_ID}\n")
    for title, link in get_all_bigquery_links().items():
        print(f"[{title}]:\n  {link}\n")
    print("=" * 70)
