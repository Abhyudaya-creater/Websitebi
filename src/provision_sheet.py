"""
Automated Google Sheet Provisioner for Klaticrete Live Website BI.

Creates or verifies 'Klaticrete Live Website BI — Diagnostic Store' with
exact tabs and column headers from the pipeline specification.
Configures .env with the generated GOOGLE_SHEET_ID and tab settings.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import google.auth
from googleapiclient.discovery import build

from src.sheets_writer import (
    HEADERS_FINDINGS,
    HEADERS_ISSUE_REGISTER,
    HEADERS_TEST_RUNS,
    HEADERS_URL_INVENTORY,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sheet_provisioner")

SPREADSHEET_TITLE = "Klaticrete Live Website BI — Diagnostic Store"
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"


def get_clients() -> Tuple[Any, Any]:
    """Initialize Sheets and Drive clients with ADC."""
    credentials, project = google.auth.default(scopes=SCOPES)
    sheets_service = build("sheets", "v4", credentials=credentials, cache_discovery=False)
    drive_service = build("drive", "v3", credentials=credentials, cache_discovery=False)
    return sheets_service, drive_service


def find_existing_spreadsheet(drive_service: Any) -> Optional[Tuple[str, str]]:
    """Search for an existing non-trashed spreadsheet matching SPREADSHEET_TITLE."""
    try:
        query = (
            f"name = '{SPREADSHEET_TITLE}' and "
            "mimeType = 'application/vnd.google-apps.spreadsheet' and "
            "trashed = false"
        )
        response = drive_service.files().list(
            q=query,
            spaces="drive",
            fields="files(id, name, webViewLink)",
        ).execute()

        files = response.get("files", [])
        if files:
            target = files[0]
            logger.info(f"Found existing spreadsheet: {target['name']} (ID: {target['id']})")
            return target["id"], target.get("webViewLink", "")
    except Exception as exc:
        logger.warning(f"Could not query Drive files: {exc}. Proceeding with creation check.")
    return None


def create_diagnostic_spreadsheet(sheets_service: Any) -> Tuple[str, str]:
    """Create a new Google Spreadsheet with the 4 required tabs and exact schemas."""
    spreadsheet_body = {
        "properties": {
            "title": SPREADSHEET_TITLE,
            "locale": "en_US",
            "autoRecalc": "ON_CHANGE",
        },
        "sheets": [
            {
                "properties": {
                    "title": "Test_Runs",
                    "index": 0,
                    "gridProperties": {"frozenRowCount": 1},
                }
            },
            {
                "properties": {
                    "title": "Findings",
                    "index": 1,
                    "gridProperties": {"frozenRowCount": 1},
                }
            },
            {
                "properties": {
                    "title": "Issue_Register",
                    "index": 2,
                    "gridProperties": {"frozenRowCount": 1},
                }
            },
            {
                "properties": {
                    "title": "URL_Inventory",
                    "index": 3,
                    "gridProperties": {"frozenRowCount": 1},
                }
            },
        ],
    }

    logger.info(f"Creating new spreadsheet: '{SPREADSHEET_TITLE}'...")
    created = sheets_service.spreadsheets().create(
        body=spreadsheet_body,
        fields="spreadsheetId,spreadsheetUrl,sheets.properties",
    ).execute()

    spreadsheet_id = created["spreadsheetId"]
    spreadsheet_url = created.get("spreadsheetUrl", f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit")
    logger.info(f"Spreadsheet successfully created! ID: {spreadsheet_id}")

    # Populate header rows in each sheet tab
    header_data = [
        {"range": "Test_Runs!A1:N1", "values": [HEADERS_TEST_RUNS]},
        {"range": "Findings!A1:O1", "values": [HEADERS_FINDINGS]},
        {"range": "Issue_Register!A1:L1", "values": [HEADERS_ISSUE_REGISTER]},
        {"range": "URL_Inventory!A1:G1", "values": [HEADERS_URL_INVENTORY]},
    ]

    # Include default baseline URL inventory row
    default_url_row = [
        "https://myklaticrete.com/",
        "homepage",
        "P0",
        "TRUE",
        "desktop",
        "WebOps",
        "",
    ]
    header_data.append({"range": "URL_Inventory!A2:G2", "values": [default_url_row]})

    sheets_service.spreadsheets().values().batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={"valueInputOption": "USER_ENTERED", "data": header_data},
    ).execute()
    logger.info("Headers and initial URL Inventory seeded successfully.")

    return spreadsheet_id, spreadsheet_url


def share_with_service_account(drive_service: Any, spreadsheet_id: str, sa_email: str) -> None:
    """Grant Editor/writer permission on the spreadsheet to the runtime service account."""
    try:
        drive_service.permissions().create(
            fileId=spreadsheet_id,
            body={
                "type": "user",
                "role": "writer",
                "emailAddress": sa_email,
            },
            fields="id",
        ).execute()
        logger.info(f"Granted writer access on spreadsheet to {sa_email}")
    except Exception as exc:
        logger.warning(f"Could not share with service account {sa_email}: {exc}")


def update_env_file(spreadsheet_id: str) -> None:
    """Write or update .env with GOOGLE_SHEET_ID and standard tab configurations."""
    env_content = f"""# Google Sheets Integration (Automated Provisioning)
GOOGLE_SHEET_ID={spreadsheet_id}

# Tab Names
TAB_TEST_RUNS=Test_Runs
TAB_FINDINGS=Findings
TAB_ISSUE_REGISTER=Issue_Register
TAB_URL_INVENTORY=URL_Inventory

# Pipeline Operational Settings
DRY_RUN=false
LOG_LEVEL=INFO
MAX_RETRIES=3
RETRY_BACKOFF_FACTOR=1.5
"""
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write(env_content)
    logger.info(f"Saved configuration to {ENV_PATH}")


def provision() -> Tuple[str, str]:
    """Execute provisioning workflow and return (spreadsheet_id, spreadsheet_url)."""
    sheets_service, drive_service = get_clients()

    existing = find_existing_spreadsheet(drive_service)
    if existing:
        spreadsheet_id, url = existing
        logger.info(f"Reusing existing spreadsheet ID: {spreadsheet_id}")
    else:
        spreadsheet_id, url = create_diagnostic_spreadsheet(sheets_service)

    # Automatically share with dedicated runtime service account if configured
    sa_email = os.getenv("GCP_SERVICE_ACCOUNT_EMAIL", "").strip()
    if sa_email:
        share_with_service_account(drive_service, spreadsheet_id, sa_email)

    update_env_file(spreadsheet_id)
    return spreadsheet_id, url


if __name__ == "__main__":
    try:
        sid, url = provision()
        print("\n" + "=" * 60)
        print("GOOGLE SHEET PROVISIONING COMPLETED")
        print(f"  Spreadsheet ID:  {sid}")
        print(f"  Spreadsheet URL: {url}")
        print("=" * 60 + "\n")
    except Exception as err:
        logger.error(f"Provisioning failed: {err}")
        sys.exit(1)
