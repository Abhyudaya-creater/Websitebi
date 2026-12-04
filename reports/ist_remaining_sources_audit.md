# Audit of Remaining Website BI Report Sources for IST Compatibility

**Date & Time**: 2026-10-15T14:38:00+05:30 (09:08:00 UTC)  
**Author**: Senior Analytics Engineer & Google Cloud BI Reliability Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  
**Target Timezone**: `Asia/Kolkata` (Indian Standard Time, `+05:30`, label: `IST`)  

---

## 1. Executive Summary

Following the successful production deployment and live verification of `v_test_runs_ist`, this audit evaluates the remaining raw storage tables in BigQuery:
- `findings` (34 rows, 15 columns)
- `issue_register` (11 rows, 12 columns)
- `url_inventory` (5 rows, 7 columns)

The audit determines:
1. Which active reports, tabs, and connectors currently read each source.
2. Whether the four already-deployed curated views (`v_technical_diagnostics`, `v_performance_intelligence`, `v_issues_and_reliability`, and `v_url_coverage_trends`) already satisfy the reporting requirements.
3. Whether deploying the remaining prepared views (`v_findings_ist`, `v_issue_register_ist`, `v_url_inventory_ist`) is genuinely justified or redundant.
4. Access limitations regarding Google Sheets connected sheets metadata.

---

## 2. Comprehensive Status Table

| Raw Storage Table | Active Report / Tab Name | Verified Source Object | Status | IST Readiness | Proposed View (if needed) | Evidence | Next Action |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| **`test_runs`** | `test_runs` (Sheet tab `gid=209684859`) | `test_runs` (TABLE) | **Deployed** | **IST-Ready in BigQuery** | `v_test_runs_ist` (Deployed) | 15 rows, 20 cols verified live in BigQuery. | Switch Connected Sheet source to `v_test_runs_ist`. |
| **`test_runs`** | Website Health Command Center | `v_website_health_command_center` (VIEW) | **Deployed** | **IST-Ready in BigQuery** | Already Deployed | 14 rows, 35 cols with `test_timestamp_formatted_ist`. | Refresh Connected Sheet data source. |
| **`test_runs`** | Latest Health Scorecard | `v_latest_website_health` (VIEW) | **Deployed** | **IST-Ready in BigQuery** | Already Deployed | 1 row, 35 cols (`2026-10-15 11:48:26 IST`). | Point scorecard cell to `test_timestamp_formatted_ist`. |
| **`findings`** | Technical Diagnostics Dashboard | `v_technical_diagnostics` (VIEW) | **Deployed** | **IST-Ready in BigQuery** | Existing View Sufficient | 34 rows, 24 cols with `detected_formatted_ist`. | Use existing curated view `v_technical_diagnostics`. |
| **`findings`** | Performance Intelligence Dashboard | `v_performance_intelligence` (VIEW) | **Deployed** | **IST-Ready in BigQuery** | Existing View Sufficient | 4 rows, 19 cols with `detected_formatted_ist`. | Use existing curated view `v_performance_intelligence`. |
| **`findings`** | Raw `Findings` Extract Tab | `findings` (TABLE) | **Unverified** | **UTC-Only in Raw Table** | `v_findings_ist` (Prepared) | In-sheet connector metadata requires spreadsheet OAuth. | Verify if a raw `Findings` tab exists in sheet. |
| **`issue_register`** | Issues & Reliability Dashboard | `v_issues_and_reliability` (VIEW) | **Deployed** | **IST-Ready in BigQuery** | Existing View Sufficient | 11 rows, 24 cols with `first_seen_ist` and `last_seen_formatted_ist`. | Use existing curated view `v_issues_and_reliability`. |
| **`issue_register`** | Raw `Issue_Register` Extract Tab | `issue_register` (TABLE) | **Unverified** | **UTC-Only in Raw Table** | `v_issue_register_ist` (Prepared) | In-sheet connector metadata requires spreadsheet OAuth. | Verify if a raw `Issue_Register` tab exists in sheet. |
| **`url_inventory`** | URL Coverage & Trends Dashboard | `v_url_coverage_trends` (VIEW) | **Deployed** | **IST-Ready in BigQuery** | Existing View Superior | 5 rows, 17 cols with dynamic run timestamps & IST recency. | Use existing curated view `v_url_coverage_trends`. |
| **`url_inventory`** | Raw `URL_Inventory` Config Tab | `url_inventory` (TABLE) | **Unverified** | **UTC-Only in Raw Table** | `v_url_inventory_ist` (Prepared) | Static config table; lacks dynamic execution aggregation. | Prefer `v_url_coverage_trends` over static raw table. |

---

## 3. Detailed Source-by-Source Investigation

### A. Raw Table: `findings`
- **Physical Table Schema**: 15 columns (`finding_id`, `test_run_id`, `issue_key`, `detected_at`, `url`, `category`, `severity`, `title`, `description`, `evidence`, `resource_url`, `http_status`, `confidence`, `suggested_action`, `source_tool`).
- **Row Count**: 34 rows across 14 live test runs.
- **Timestamp Semantics**: `detected_at` is a canonical UTC `TIMESTAMP`.
- **Existing Curated Views**:
  - `v_technical_diagnostics`: Joins `findings` with `test_runs` on `test_run_id`. Contains all 15 findings columns PLUS `tested_url`, `browser_version`, `device_profile`, and 6 IST presentation columns (`detected_datetime_ist`, `detected_date_ist`, `detected_time_ist`, `detected_formatted_ist`, `reporting_timezone`, `reporting_timezone_label`). Total: 24 columns, 34 rows.
  - `v_performance_intelligence`: Filters `findings` where `category = 'performance'`. Contains all performance metrics and 6 IST columns. Total: 19 columns, 4 rows.
- **Evaluation**: Both `v_technical_diagnostics` and `v_performance_intelligence` are already deployed and 100% IST-ready in BigQuery. If any dashboard page or Connected Sheet tab reports on technical diagnostics or console/network defects, pointing it to `v_technical_diagnostics` is strictly superior to raw `findings`.
- **Prepared View `v_findings_ist`**: Retains the exact 15 unjoined columns and appends the 6 IST fields. It is only required if a consumer strictly requires the unjoined table structure.

### B. Raw Table: `issue_register`
- **Physical Table Schema**: 12 columns (`issue_key`, `title`, `category`, `severity`, `first_seen_at`, `last_seen_at`, `occurrence_count`, `affected_urls`, `status`, `owner`, `recommended_action`, `last_verified_at`).
- **Row Count**: 11 rows.
- **Timestamp Semantics**: `first_seen_at` and `last_seen_at` are canonical UTC `TIMESTAMP`. `last_verified_at` is `STRING` (all values currently NULL).
- **Existing Curated View**:
  - `v_issues_and_reliability`: Contains all 12 issue register columns PLUS calculated metrics (`days_active`, `observed_in_latest_run`, `is_active`, `severity_rank`), and IST fields (`first_seen_ist`, `first_seen_date_ist`, `last_seen_ist`, `last_seen_date_ist`, `last_seen_formatted_ist`, `last_verified_ist`, `reporting_timezone`, `reporting_timezone_label`). Total: 24 columns, 11 rows.
- **Evaluation**: `v_issues_and_reliability` has the exact same 11 rows as `issue_register` and provides the necessary issue lifecycle indicators.
- **Prepared View `v_issue_register_ist`**: Retains the exact 12 columns in order and appends the 7 IST fields. It is only needed if an existing sheet formula depends on column positions that are shifted by `v_issues_and_reliability`.

### C. Raw Table: `url_inventory`
- **Physical Table Schema**: 7 columns (`url`, `page_type`, `priority`, `enabled`, `test_profile`, `owner`, `last_tested_at`).
- **Row Count**: 5 rows.
- **Timestamp Semantics**: `last_tested_at` is a canonical UTC `TIMESTAMP`.
- **Existing Curated View**:
  - `v_url_coverage_trends`: Enriches the 5 inventory URLs with live dynamic subqueries calculating `MAX(r.test_timestamp)`, `total_test_runs_count`, `freshness_status` ('Tested within 24h', etc.), and IST fields (`last_tested_ist`, `last_tested_date_ist`, `last_tested_time_ist`, `last_tested_formatted_ist`, `latest_test_datetime_ist`). Total: 17 columns, 5 rows.
- **Evaluation**: Raw `url_inventory` contains static configuration. Reporting from raw `url_inventory` is an anti-pattern because its `last_tested_at` timestamp is static and does not reflect real-time audit activity. `v_url_coverage_trends` should always be the source for URL coverage reporting.
- **Prepared View `v_url_inventory_ist`**: Prepared in code, but deployment is NOT recommended because `v_url_coverage_trends` is the true reporting source.

---

## 4. Access Limitations & Manual Verification Protocol

- **Permission Scope**: The local execution environment operates with Google Cloud ADC permissions (`https://www.googleapis.com/auth/cloud-platform`), which grants full query and metadata access to BigQuery, Cloud Run, and Cloud Logging.
- **Spreadsheet Scope**: The ADC token does not include the Google Drive / Google Sheets REST API scope (`https://www.googleapis.com/auth/spreadsheets`). Consequently, programmatic inspection of sheet tabs and Connected Sheets metadata in `<CONNECTED_SHEET_ID>` returns HTTP 403 `ACCESS_TOKEN_SCOPE_INSUFFICIENT`.
- **Manual Verification Steps for Sheet Owner**:
  1. Open spreadsheet [`https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/`](https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/).
  2. Inspect the bottom tab bar to see all active tabs (e.g. `test_runs`, `Findings`, `Issue_Register`, `Dashboard`).
  3. For any tab with a "Connected to BigQuery" pill, click **Connection settings** in the bottom-left corner.
  4. Note the selected BigQuery dataset and object (Table vs View).
  5. If the tab connects to a raw table (`findings`, `issue_register`, or `url_inventory`), follow the deployment plan below.
