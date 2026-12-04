# Deployment Plan: Standardizing IST Reporting Across All Reports

**Date & Time**: 2026-10-15T14:26:00+05:30 (08:56:00 UTC)  
**Author**: Senior Data Engineer, BigQuery Engineer & BI Reporting Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**BigQuery Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  

---

## 1. Classification of All Reports

| Category | Reports / Data Sources in Category | Status & Implementation Status | Action Required |
| :--- | :--- | :--- | :--- |
| **Category A: Already IST-Ready in BigQuery** | 1. `v_website_health_command_center`<br>2. `v_latest_website_health`<br>3. `v_issues_and_reliability`<br>4. `v_performance_intelligence`<br>5. `v_technical_diagnostics`<br>6. `v_url_coverage_trends` | **100% Deployed & Verified Live in BigQuery** | **Zero BigQuery changes required**. If a Google Sheet tab or Looker Studio chart consumes any of these views, perform a data refresh to pull the new fields. |
| **Category B: Requires a Dedicated Reporting View** | 1. Raw `test_runs` connected sheet (`gid=209684859`)<br>2. Raw `findings` table connections<br>3. Raw `issue_register` table connections<br>4. Raw `url_inventory` table connections | **Design Validated via Dry-Runs** | Deploy dedicated backward-compatible views that retain 100% of raw columns in exact sequence and append IST fields. |
| **Category C: Requires a Google Sheets Source Change** | Connected Sheet tab `gid=209684859` in `https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/edit?gid=209684859#gid=209684859` | **Current Source: Raw TABLE `test_runs`** | In Google Sheets, update the Connected Sheet data source from `test_runs` (TABLE) to `v_test_runs_ist` (VIEW). |
| **Category D: Unverified External Reports** | Any additional ad-hoc private Google Sheets or Looker Studio reports outside the inspected links | **Pending Identification** | Inspect the connection details of each report to verify whether it connects to a raw table or a curated view. |

---

## 2. Proposed SQL DDL for Dedicated Reporting Views

To support reports connected directly to raw tables without altering physical tables, the following four lightweight, 100% backward-compatible views are proposed:

### 1. Dedicated View: `v_test_runs_ist` (For `test_runs` tab)
```sql
CREATE OR REPLACE VIEW `martech-end-to-end-bi-project.klaticrete_website_bi.v_test_runs_ist` AS
SELECT
  -- Preserve exact 14 columns of test_runs table in sequence
  r.test_run_id,
  r.test_timestamp,
  r.tested_url,
  r.final_url,
  r.page_title,
  r.browser_version,
  r.viewport_width,
  r.viewport_height,
  r.device_profile,
  r.run_status,
  r.duration_ms,
  r.console_error_count,
  r.failed_request_count,
  r.report_version,
  -- Additive IST reporting fields
  DATETIME(r.test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,
  DATE(r.test_timestamp, 'Asia/Kolkata') AS test_date_ist,
  TIME(r.test_timestamp, 'Asia/Kolkata') AS test_time_ist,
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', r.test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist,
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `martech-end-to-end-bi-project.klaticrete_website_bi.test_runs` r;
```

### 2. Dedicated View: `v_findings_ist` (For `findings` tab)
```sql
CREATE OR REPLACE VIEW `martech-end-to-end-bi-project.klaticrete_website_bi.v_findings_ist` AS
SELECT
  -- Preserve exact 15 columns of findings table in sequence
  f.finding_id,
  f.test_run_id,
  f.issue_key,
  f.detected_at,
  f.url,
  f.category,
  f.severity,
  f.title,
  f.description,
  f.evidence,
  f.resource_url,
  f.http_status,
  f.confidence,
  f.suggested_action,
  f.source_tool,
  -- Additive IST reporting fields
  DATETIME(f.detected_at, 'Asia/Kolkata') AS detected_datetime_ist,
  DATE(f.detected_at, 'Asia/Kolkata') AS detected_date_ist,
  TIME(f.detected_at, 'Asia/Kolkata') AS detected_time_ist,
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata') AS detected_formatted_ist,
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `martech-end-to-end-bi-project.klaticrete_website_bi.findings` f;
```

### 3. Dedicated View: `v_issue_register_ist` (For `issue_register` tab)
```sql
CREATE OR REPLACE VIEW `martech-end-to-end-bi-project.klaticrete_website_bi.v_issue_register_ist` AS
SELECT
  -- Preserve exact 12 columns of issue_register table in sequence
  i.issue_key,
  i.title,
  i.category,
  i.severity,
  i.first_seen_at,
  i.last_seen_at,
  i.occurrence_count,
  i.affected_urls,
  i.status,
  i.owner,
  i.recommended_action,
  i.last_verified_at,
  -- Additive IST reporting fields
  DATETIME(i.first_seen_at, 'Asia/Kolkata') AS first_seen_ist,
  DATE(i.first_seen_at, 'Asia/Kolkata') AS first_seen_date_ist,
  DATETIME(i.last_seen_at, 'Asia/Kolkata') AS last_seen_ist,
  DATE(i.last_seen_at, 'Asia/Kolkata') AS last_seen_date_ist,
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', i.last_seen_at, 'Asia/Kolkata') AS last_seen_formatted_ist,
  SAFE.DATETIME(SAFE_CAST(i.last_verified_at AS TIMESTAMP), 'Asia/Kolkata') AS last_verified_ist,
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `martech-end-to-end-bi-project.klaticrete_website_bi.issue_register` i;
```

### 4. Dedicated View: `v_url_inventory_ist` (For `url_inventory` tab)
```sql
CREATE OR REPLACE VIEW `martech-end-to-end-bi-project.klaticrete_website_bi.v_url_inventory_ist` AS
SELECT
  -- Preserve exact 7 columns of url_inventory table in sequence
  u.url,
  u.page_type,
  u.priority,
  u.enabled,
  u.test_profile,
  u.owner,
  u.last_tested_at,
  -- Additive IST reporting fields
  DATETIME(u.last_tested_at, 'Asia/Kolkata') AS last_tested_ist,
  DATE(u.last_tested_at, 'Asia/Kolkata') AS last_tested_date_ist,
  TIME(u.last_tested_at, 'Asia/Kolkata') AS last_tested_time_ist,
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', u.last_tested_at, 'Asia/Kolkata') AS last_tested_formatted_ist,
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `martech-end-to-end-bi-project.klaticrete_website_bi.url_inventory` u;
```

---

## 3. Step-by-Step Deployment & Source Migration Sequence

1. **Step 1: User Approval Gate**:
   - Present the proposed DDL and validation results. Await explicit approval before creating the new views in BigQuery.
2. **Step 2: Deploy Dedicated Views in BigQuery**:
   - Execute `CREATE VIEW` for `v_test_runs_ist` (and optionally `v_findings_ist`, `v_issue_register_ist`, `v_url_inventory_ist`).
   - Run verification queries to confirm row counts match underlying tables exactly.
3. **Step 3: Update Google Sheet Source (`gid=209684859`)**:
   - In Google Sheets (`<CONNECTED_SHEET_ID>`), open the `test_runs` connected sheet tab.
   - Click `Data > Data connectors > Connect to BigQuery` (or click the connection settings at the bottom).
   - Change the source from `test_runs` (TABLE) to `v_test_runs_ist` (VIEW).
   - Click **Apply / Refresh**.
4. **Step 4: Verify In-Sheet Column Projection**:
   - Confirm columns A–N remain unchanged.
   - Confirm columns O–T display the new IST fields (`test_datetime_ist`, `test_date_ist`, `test_timestamp_formatted_ist`).
   - Confirm that row `diag_klaticrete_20261015_022206` displays `test_date_ist = 2026-10-15` and `test_timestamp_formatted_ist = 2026-10-15 02:22:06 IST`.

---

## 4. Safety Guarantees & Zero-Risk Rollback

- **No Destructive Action**: Underlying tables `test_runs`, `findings`, `issue_register`, and `url_inventory` remain 100% read-only and unmutated.
- **No Configuration Drift**: Cloud Scheduler `klaticrete-bi-scheduled-audit` (cadence `0 */6 * * *`), Cloud Run Job `klaticrete-diagnostic-job`, billing budgets, and IAM bindings remain untouched.
- **Rollback Option**: If `v_test_runs_ist` is deployed and the user ever wishes to revert, simply drop the view or switch the Connected Sheet source back to `test_runs`.
