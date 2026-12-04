# Comprehensive Inventory of All Klaticrete Website BI Reports & Data Sources

**Date & Time**: 2026-10-15T14:23:00+05:30 (08:53:00 UTC)  
**Author**: Senior Data Engineer, BigQuery Engineer & BI Reporting Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**BigQuery Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  
**Canonical Reporting Timezone**: `Asia/Kolkata` (Indian Standard Time, `+05:30`, label: `IST`)  

---

## 1. Executive Summary

This inventory audits every reporting interface, export, tab, and underlying BigQuery data source across the Klaticrete Website BI project. 

The investigation confirms that:
1. **Curated Analytical Views**: All six curated views (`v_website_health_command_center`, `v_latest_website_health`, `v_issues_and_reliability`, `v_performance_intelligence`, `v_technical_diagnostics`, and `v_url_coverage_trends`) have already been deployed with explicit, backward-compatible Indian Standard Time (IST) reporting fields (`DATETIME`, `DATE`, `TIME`, and formatted `IST` string columns).
2. **Direct Raw Table Connections**: Connected Sheets tabs or external exports connected directly to physical raw tables (e.g., the `test_runs` tab at gid `209684859` in Google Sheets) only receive raw stored columns without computed IST fields because raw BigQuery storage tables do not dynamically generate calculated columns.
3. **Preservation Principle**: Under no circumstances should raw historical records or table schemas be mutated. Instead, direct raw table consumers must be provided with dedicated, 100% column-order-preserving reporting views (e.g. `v_test_runs_ist`).

---

## 2. Detailed Report-by-Report Source Inventory

### Report 1: Raw `test_runs` Connected Sheet Tab / Export
- **Report / Tab Identifier**: `test_runs` (Google Sheet tab `gid=209684859` in `https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/edit?gid=209684859#gid=209684859`).
- **Actual BigQuery Source Object**: Raw Storage Table `martech-end-to-end-bi-project.klaticrete_website_bi.test_runs` (**TABLE**).
- **Current Row Count**: Exactly **15 rows** (14 automated runs + 1 synthetic baseline run `test_001`).
- **Current Column Count**: Exactly **14 columns** in physical order:
  1. `test_run_id` (STRING)
  2. `test_timestamp` (TIMESTAMP in UTC)
  3. `tested_url` (STRING)
  4. `final_url` (STRING)
  5. `page_title` (STRING)
  6. `browser_version` (STRING)
  7. `viewport_width` (INT64)
  8. `viewport_height` (INT64)
  9. `device_profile` (STRING)
  10. `run_status` (STRING)
  11. `duration_ms` (FLOAT64)
  12. `console_error_count` (INT64)
  13. `failed_request_count` (INT64)
  14. `report_version` (STRING)
- **Timestamp Fields Used**: `test_timestamp` (canonical UTC instant).
- **Whether Appropriate IST Fields Already Exist**: **NO**. The raw storage table only holds canonical UTC instants.
- **Date Grouping**: Groups by UTC calendar date. Audits after 18:30 UTC appear on the prior calendar day.
- **Action Required**: **Requires a dedicated backward-compatible reporting view (`v_test_runs_ist`) AND a Google Sheets source change**.

---

### Report 2: Website Health Command Center
- **Report / Tab Identifier**: Command Center / Executive Diagnostic Overview.
- **Actual BigQuery Source Object**: Curated View `martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center` (**VIEW**).
- **Current Row Count**: **14 rows** (filters synthetic run `test_001`).
- **Current Column Count**: **35 columns**.
- **Timestamp Fields Used**:
  - `test_timestamp` (TIMESTAMP, canonical UTC retained for sorting and backward compatibility)
  - `test_datetime_ist` (DATETIME, `Asia/Kolkata`)
  - `test_date_ist` (DATE, `Asia/Kolkata`)
  - `test_time_ist` (TIME, `Asia/Kolkata`)
  - `test_timestamp_formatted_ist` (STRING, e.g. `'2026-10-15 11:48:26 IST'`)
  - `reporting_timezone` (`'Asia/Kolkata'`)
  - `reporting_timezone_label` (`'IST'`)
- **Whether Appropriate IST Fields Already Exist**: **YES — Already IST-Ready in BigQuery**.
- **Date Grouping**: Properly groups by `test_date_ist` (Indian business day).
- **Action Required**: **No BigQuery view change required**. Connected Sheets consumers should refresh data to expose new columns.

---

### Report 3: Latest Website Health Summary (Scorecard)
- **Report / Tab Identifier**: Single-Row Health KPI Scorecard.
- **Actual BigQuery Source Object**: Curated View `martech-end-to-end-bi-project.klaticrete_website_bi.v_latest_website_health` (**VIEW**).
- **Current Row Count**: Exactly **1 row** (strictly filtered to `is_latest_run = TRUE`).
- **Current Column Count**: **35 columns** (inherits all Command Center fields).
- **Timestamp Fields Used**:
  - `test_timestamp` (canonical UTC: `2026-10-15 06:18:26+00:00`)
  - `test_datetime_ist` (`2026-10-15 11:48:26`)
  - `test_date_ist` (`2026-10-15`)
  - `test_time_ist` (`11:48:26`)
  - `test_timestamp_formatted_ist` (`2026-10-15 11:48:26 IST`)
- **Whether Appropriate IST Fields Already Exist**: **YES — Already IST-Ready in BigQuery**.
- **Date Grouping**: N/A (single-row grain).
- **Action Required**: **No BigQuery view change required**. Point scorecard cells to `test_timestamp_formatted_ist`.

---

### Report 4: Issue Registry and Reliability Reporting
- **Report / Tab Identifier**: Issues & Defect Tracking (or `Issue_Register` tab).
- **Actual BigQuery Source Object**:
  - *Analytical View*: `martech-end-to-end-bi-project.klaticrete_website_bi.v_issues_and_reliability` (**VIEW**, 11 rows, 24 cols).
  - *Raw Storage Table*: `martech-end-to-end-bi-project.klaticrete_website_bi.issue_register` (**TABLE**, 11 rows, 12 cols).
- **Timestamp Fields Used**: `first_seen_at`, `last_seen_at`, `last_verified_at`.
- **Whether Appropriate IST Fields Already Exist**:
  - In `v_issues_and_reliability`: **YES — Already IST-Ready in BigQuery** (`first_seen_ist`, `first_seen_date_ist`, `last_seen_ist`, `last_seen_date_ist`, `last_seen_formatted_ist`, `last_verified_ist`).
  - In raw `issue_register`: **NO** (only stores raw UTC).
- **Date Grouping**: `v_issues_and_reliability` groups active issues by Indian calendar date (`last_seen_date_ist`).
- **Action Required**:
  - If Connected Sheet connects to `v_issues_and_reliability`: **No change required**.
  - If Connected Sheet connects directly to raw table `issue_register`: Propose dedicated reporting view `v_issue_register_ist` (or point connection to `v_issues_and_reliability`).

---

### Report 5: Performance Intelligence
- **Report / Tab Identifier**: Performance Diagnostics & Lab Timing Bottlenecks.
- **Actual BigQuery Source Object**: Curated View `martech-end-to-end-bi-project.klaticrete_website_bi.v_performance_intelligence` (**VIEW**).
- **Current Row Count**: **4 rows** (performance category findings).
- **Current Column Count**: **19 columns**.
- **Timestamp Fields Used**: `detected_at` (UTC), `detected_datetime_ist`, `detected_date_ist`, `detected_time_ist`, `detected_formatted_ist`.
- **Whether Appropriate IST Fields Already Exist**: **YES — Already IST-Ready in BigQuery**.
- **Date Grouping**: Groups by `detected_date_ist`.
- **Action Required**: **No BigQuery view change required**.

---

### Report 6: Technical Diagnostics & Raw Findings
- **Report / Tab Identifier**: Technical Diagnostics (or `Findings` tab).
- **Actual BigQuery Source Object**:
  - *Analytical View*: `martech-end-to-end-bi-project.klaticrete_website_bi.v_technical_diagnostics` (**VIEW**, 34 rows, 24 cols).
  - *Raw Storage Table*: `martech-end-to-end-bi-project.klaticrete_website_bi.findings` (**TABLE**, 34 rows, 15 cols).
- **Timestamp Fields Used**: `detected_at`.
- **Whether Appropriate IST Fields Already Exist**:
  - In `v_technical_diagnostics`: **YES — Already IST-Ready in BigQuery** (`detected_datetime_ist`, `detected_date_ist`, `detected_time_ist`, `detected_formatted_ist`).
  - In raw `findings`: **NO** (only stores raw UTC).
- **Date Grouping**: In `v_technical_diagnostics`, groups by `detected_date_ist`.
- **Action Required**:
  - If Connected Sheet connects to `v_technical_diagnostics`: **No change required**.
  - If Connected Sheet connects directly to raw table `findings`: Propose dedicated reporting view `v_findings_ist` (or point connection to `v_technical_diagnostics`).

---

### Report 7: URL Coverage Trends & Inventory
- **Report / Tab Identifier**: URL Coverage Trends (or `URL_Inventory` tab).
- **Actual BigQuery Source Object**:
  - *Analytical View*: `martech-end-to-end-bi-project.klaticrete_website_bi.v_url_coverage_trends` (**VIEW**, 5 rows, 17 cols).
  - *Raw Storage Table*: `martech-end-to-end-bi-project.klaticrete_website_bi.url_inventory` (**TABLE**, 5 rows, 7 cols).
- **Timestamp Fields Used**: `last_tested_at`, `latest_test_timestamp`.
- **Whether Appropriate IST Fields Already Exist**:
  - In `v_url_coverage_trends`: **YES — Already IST-Ready in BigQuery** (`last_tested_ist`, `last_tested_date_ist`, `last_tested_time_ist`, `last_tested_formatted_ist`, `latest_test_datetime_ist`).
  - In raw `url_inventory`: **NO** (only stores raw UTC).
- **Date Grouping**: Computes rolling freshness hours and evaluates recency relative to Indian local time.
- **Action Required**:
  - If Connected Sheet connects to `v_url_coverage_trends`: **No change required**.
  - If Connected Sheet connects directly to raw table `url_inventory`: Propose dedicated reporting view `v_url_inventory_ist` (or point connection to `v_url_coverage_trends`).

---

## 3. Summary Classification Matrix

| Report / Source | BigQuery Object Type | Status | Required Resolution Path |
| :--- | :---: | :---: | :--- |
| **`v_website_health_command_center`** | `VIEW` | **Already IST-Ready in BigQuery** | No BigQuery change; refresh Connected Sheets. |
| **`v_latest_website_health`** | `VIEW` | **Already IST-Ready in BigQuery** | No BigQuery change; point scorecard to `test_timestamp_formatted_ist`. |
| **`v_issues_and_reliability`** | `VIEW` | **Already IST-Ready in BigQuery** | No BigQuery change; refresh Connected Sheets. |
| **`v_performance_intelligence`** | `VIEW` | **Already IST-Ready in BigQuery** | No BigQuery change; refresh Connected Sheets. |
| **`v_technical_diagnostics`** | `VIEW` | **Already IST-Ready in BigQuery** | No BigQuery change; refresh Connected Sheets. |
| **`v_url_coverage_trends`** | `VIEW` | **Already IST-Ready in BigQuery** | No BigQuery change; refresh Connected Sheets. |
| **Raw `test_runs` (Sheet Tab)** | `TABLE` | **Requires Dedicated Reporting View** | Deploy `v_test_runs_ist` & update Connected Sheet source. |
| **Raw `findings` (if connected directly)**| `TABLE` | **Requires Dedicated Reporting View** | Deploy `v_findings_ist` (or switch source to `v_technical_diagnostics`). |
| **Raw `issue_register` (if connected directly)**| `TABLE` | **Requires Dedicated Reporting View** | Deploy `v_issue_register_ist` (or switch source to `v_issues_and_reliability`). |
| **Raw `url_inventory` (if connected directly)**| `TABLE` | **Requires Dedicated Reporting View** | Deploy `v_url_inventory_ist` (or switch source to `v_url_coverage_trends`). |
