"""
Inspect Google Sheet structure, tabs, Connected Sheets data source, formulas, and charts.
"""
import os
import json
import google.auth
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()
sheet_id = os.getenv("GOOGLE_SHEET_ID", "").strip()
if not sheet_id:
    raise ValueError("Set GOOGLE_SHEET_ID in your .env file before running inspect_sheet.py")

scopes = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]

credentials, project = google.auth.default(scopes=scopes)
service = build("sheets", "v4", credentials=credentials)

# Fetch spreadsheet metadata
spreadsheet = service.spreadsheets().get(
    spreadsheetId=sheet_id,
    includeGridData=False
).execute()

print("SPREADSHEET TITLE:", spreadsheet.get("properties", {}).get("title"))
print("DATA SOURCES:", json.dumps(spreadsheet.get("dataSources", []), indent=2))
print("DATA SOURCE SCHEDULES:", json.dumps(spreadsheet.get("dataSourceSchedules", []), indent=2))

sheets = spreadsheet.get("sheets", [])
print(f"\nFOUND {len(sheets)} SHEETS / TABS:")
for s in sheets:
    props = s.get("properties", {})
    sheet_id_num = props.get("sheetId")
    title = props.get("title")
    sheet_type = props.get("sheetType")
    grid = props.get("gridProperties", {})
    data_source_sheet_prop = s.get("dataSourceSheetProperties", {})
    charts = s.get("charts", [])
    print(f"  Tab: '{title}' (ID: {sheet_id_num}, Type: {sheet_type}, Rows: {grid.get('rowCount')}, Cols: {grid.get('columnCount')})")
    if data_source_sheet_prop:
        print(f"    Connected Sheet DataSourceId: {data_source_sheet_prop.get('dataSourceId')}")
    if charts:
        print(f"    Charts count: {len(charts)}")

# For each sheet, let's sample the top rows or values
for s in sheets:
    title = s.get("properties", {}).get("title")
    try:
        res = service.spreadsheets().values().get(
            spreadsheetId=sheet_id,
            range=f"'{title}'!A1:Z10",
            valueRenderOption="FORMATTED_VALUE"
        ).execute()
        vals = res.get("values", [])
        print(f"\n--- Tab '{title}' Top Rows ({len(vals)}) ---")
        for idx, row in enumerate(vals[:5]):
            print(f"  Row {idx+1}: {row[:8]}")
    except Exception as e:
        print(f"  Error reading values from '{title}': {e}")
