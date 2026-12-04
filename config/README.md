# Configuration & Google Sheets Setup Guide

This document outlines authentication, environment configuration, and spreadsheet structure for the **Klaticrete Live Website BI** diagnostic data pipeline.

---

## 1. Authentication: Application Default Credentials (ADC)

The pipeline uses the official Google Cloud Python client with Application Default Credentials (ADC).

### Option A: Local Development (gcloud CLI)
Run the following in your terminal:
```bash
gcloud auth application-default login --scopes=https://www.googleapis.com/auth/spreadsheets
```
This stores credentials locally in your user profile for ADC discovery.

### Option B: Service Account (Automated / CI / Cloud Run)
1. In Google Cloud Console, enable the **Google Sheets API**.
2. Create a Service Account (e.g., `klaticrete-sheets-writer@<PROJECT_ID>.iam.gserviceaccount.com`).
3. Create and download a JSON key file.
4. Set the environment variable:
   ```bash
   GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
   ```
5. **Critical step**: Share your Google Sheet with the Service Account email address as an **Editor**.

---

## 2. Environment Variables

Copy `.env.example` to `.env` and configure:

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GOOGLE_SHEET_ID` | Yes (for live writes) | None | Google Spreadsheet ID (from Sheet URL) |
| `GOOGLE_APPLICATION_CREDENTIALS` | Optional | None | Path to service account key file |
| `TAB_TEST_RUNS` | No | `Test_Runs` | Tab name for test run execution metadata |
| `TAB_FINDINGS` | No | `Findings` | Tab name for immutable diagnostic findings |
| `TAB_ISSUE_REGISTER` | No | `Issue_Register` | Tab name for deduplicated issue lifecycle records |
| `TAB_URL_INVENTORY` | No | `URL_Inventory` | Tab name for monitored URL targets |
| `DRY_RUN` | No | `false` | When `true`, skips external Sheets API calls |
| `LOG_LEVEL` | No | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `MAX_RETRIES` | No | `3` | Maximum retry attempts for transient API errors |
| `RETRY_BACKOFF_FACTOR` | No | `1.5` | Exponential backoff factor for retries |

---

## 3. Spreadsheet Data Model (4 Tabs)

Ensure the Google Spreadsheet contains the following 4 tabs and exact column headers:

### Tab 1: `Test_Runs`
Stores execution metadata per test run.
```text
test_run_id | test_timestamp | tested_url | final_url | page_title | browser_version | viewport_width | viewport_height | device_profile | run_status | duration_ms | console_error_count | failed_request_count | report_version
```

### Tab 2: `Findings`
Immutable, audit-ready log of all discrete errors, anomalies, and observations.
```text
finding_id | test_run_id | issue_key | detected_at | url | category | severity | title | description | evidence | resource_url | http_status | confidence | suggested_action | source_tool
```

### Tab 3: `Issue_Register`
Deduplicated, lifecycle-managed view of identified problems.
```text
issue_key | title | category | severity | first_seen_at | last_seen_at | occurrence_count | affected_urls | status | owner | recommended_action | last_verified_at
```

### Tab 4: `URL_Inventory`
Registry of target pages and monitoring configurations.
```text
url | page_type | priority | enabled | test_profile | owner | last_tested_at
```

---

## 4. Bounded Retries & Error Handling

All external writes to the Google Sheets API incorporate:
- Automatic detection of transient HTTP errors: `429` (RateLimit/Quota), `500`, `502`, `503`, `504`.
- Exponential backoff with random jitter (`backoff_factor ** attempt + jitter`).
- Structured error logging with caller provenance.
