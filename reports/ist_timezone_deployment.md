# Production Deployment & Connected Sheets Verification Report: IST Reporting

**Date & Time**: 2026-10-15T13:46:00+05:30 (08:16:00 UTC)  
**Author**: Senior Data Engineer, BigQuery Engineer & BI Reporting Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**Target Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  
**Google Sheet**: `Website_BI_Dashboard` (`<GOOGLE_SHEET_ID>`)  
**Spreadsheet Timezone**: `GMT+05:30` (`Asia/Kolkata`, confirmed)  

---

## 1. Executive Deployment Summary

The Indian Standard Time (IST, `Asia/Kolkata`, `+05:30`) reporting enhancements have been successfully deployed to production Google BigQuery across all six curated views in dataset `martech-end-to-end-bi-project.klaticrete_website_bi`.

- **Deployment Mechanism**: Standard DDL `CREATE OR REPLACE VIEW` executed via [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py).
- **Deployment Timestamp**: `2026-10-15 13:39:14 IST` (`08:09:14 UTC`).
- **Data Safety**: 100% zero data loss or mutation. Underlying tables (`test_runs`, `findings`, `issue_register`, `url_inventory`), IAM permissions, Cloud Billing budgets, Cloud Run Jobs, and Cloud Scheduler jobs remained completely untouched.
- **Rollback Readiness**: The exact before-state view queries and schemas were backed up to [`reports/backup_views_before_ist_deployment.json`](file:///d:/klaticrete/Websitebi/reports/backup_views_before_ist_deployment.json) prior to deployment.
- **Verification Status**:
  - BigQuery live views: **100% Verified Live** via read queries against production dataset.
  - Connected Sheets connector: **Configuration Confirmed** (Scheduled refresh active every 6 hours, Next: `15 Oct 16:00 - 17:00 GMT+05:30`).

---

## 2. Safety Gates Verification (Pre-Deployment Checklist)

| Safety Gate | Required Condition | Verification Finding | Status |
| :---: | :--- | :--- | :---: |
| **Gate 1** | Local Git diff & view definitions validated | All view queries matched validated SQL in `src/create_bq_views.py`. Full unit test suite (32/32 tests) passed. | **PASSED** |
| **Gate 2** | Existing production view DDL backed up | Production views backed up to `reports/backup_views_before_ist_deployment.json`. | **PASSED** |
| **Gate 3** | Scope restricted strictly to 6 curated views | Verified DDL execution only targets the 6 views. Zero table modifications, zero IAM, billing, or scheduler changes. | **PASSED** |
| **Gate 4** | Connected Sheets backward compatibility | All existing columns, types, and grain retained. New IST fields are purely additive. | **PASSED** |
| **Gate 5** | No breaking dependencies or type errors | Safe cast `SAFE.DATETIME(SAFE_CAST(last_verified_at AS TIMESTAMP), ...)` implemented for STRING field. Zero dry-run errors. | **PASSED** |
| **Gate 6** | Deployment execution | All 6 views deployed via BigQuery DDL at 13:39:14 IST. | **PASSED** |
| **Gate 7** | Live IST query verification | 06:00 UTC -> 11:30 IST, day boundary shift, and latest run verified on live production data. | **PASSED** |
| **Gate 8** | Recheck of all key view fields | Column counts, row counts, and health status verified live across all 6 views. | **PASSED** |
| **Gate 9** | Connected Sheets refresh verification | Scheduled refresh settings inspected. Three critical timeline timestamps distinguished. | **PASSED** |
| **Gate 10** | Rollback criteria & plan | Zero errors encountered; rollback was not required. Rollback plan remains documented and available. | **PASSED** |

---

## 3. Production Deployment Execution Log

DDL execution log from [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py):
```
2026-10-15 13:39:04 [INFO] Deploying curated view via DDL: martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center...
2026-10-15 13:39:06 [INFO] Successfully deployed curated view: martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center
2026-10-15 13:39:06 [INFO] Deploying curated view via DDL: martech-end-to-end-bi-project.klaticrete_website_bi.v_latest_website_health...
2026-10-15 13:39:08 [INFO] Successfully deployed curated view: martech-end-to-end-bi-project.klaticrete_website_bi.v_latest_website_health
2026-10-15 13:39:08 [INFO] Deploying curated view via DDL: martech-end-to-end-bi-project.klaticrete_website_bi.v_issues_and_reliability...
2026-10-15 13:39:10 [INFO] Successfully deployed curated view: martech-end-to-end-bi-project.klaticrete_website_bi.v_issues_and_reliability
2026-10-15 13:39:10 [INFO] Deploying curated view via DDL: martech-end-to-end-bi-project.klaticrete_website_bi.v_performance_intelligence...
2026-10-15 13:39:11 [INFO] Successfully deployed curated view: martech-end-to-end-bi-project.klaticrete_website_bi.v_performance_intelligence
2026-10-15 13:39:11 [INFO] Deploying curated view via DDL: martech-end-to-end-bi-project.klaticrete_website_bi.v_technical_diagnostics...
2026-10-15 13:39:13 [INFO] Successfully deployed curated view: martech-end-to-end-bi-project.klaticrete_website_bi.v_technical_diagnostics
2026-10-15 13:39:13 [INFO] Deploying curated view via DDL: martech-end-to-end-bi-project.klaticrete_website_bi.v_url_coverage_trends...
2026-10-15 13:39:14 [INFO] Successfully deployed curated view: martech-end-to-end-bi-project.klaticrete_website_bi.v_url_coverage_trends
```

---

## 4. Live Verification of Deployed Views

Live queries executed against the production views via [`scripts/verify_deployed_views.py`](file:///d:/klaticrete/Websitebi/scripts/verify_deployed_views.py):

### A. View Inventory & Schema Expansion
| Curated View | Production Rows | Total Columns | New IST Columns Added | Status |
| :--- | :---: | :---: | :--- | :---: |
| `v_website_health_command_center` | 14 | 35 | `test_datetime_ist`, `test_date_ist`, `test_time_ist`, `test_timestamp_formatted_ist`, `reporting_timezone`, `reporting_timezone_label` | **VERIFIED** |
| `v_latest_website_health` | 1 | 35 | Inherits all 6 command center IST columns | **VERIFIED** |
| `v_issues_and_reliability` | 11 | 24 | `first_seen_ist`, `first_seen_date_ist`, `last_seen_ist`, `last_seen_date_ist`, `last_seen_formatted_ist`, `last_verified_ist`, `reporting_timezone`, `reporting_timezone_label` | **VERIFIED** |
| `v_performance_intelligence` | 4 | 19 | `detected_datetime_ist`, `detected_date_ist`, `detected_time_ist`, `detected_formatted_ist`, `reporting_timezone`, `reporting_timezone_label` | **VERIFIED** |
| `v_technical_diagnostics` | 34 | 24 | `detected_datetime_ist`, `detected_date_ist`, `detected_time_ist`, `detected_formatted_ist`, `reporting_timezone`, `reporting_timezone_label` | **VERIFIED** |
| `v_url_coverage_trends` | 5 | 17 | `last_tested_ist`, `last_tested_date_ist`, `last_tested_time_ist`, `last_tested_formatted_ist`, `latest_test_datetime_ist`, `reporting_timezone`, `reporting_timezone_label` | **VERIFIED** |

### B. Live Query Read-Back Evidence

#### 1. Single-Row Scorecard (`v_latest_website_health`)
```
Query: SELECT * FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_latest_website_health`
Result:
  test_run_id:                   diag_live_pw_20261015_061826
  test_timestamp (UTC):          2026-10-15 06:18:26+00:00
  test_datetime_ist (IST):       2026-10-15 11:48:26
  test_date_ist (IST Date):      2026-10-15
  test_time_ist (IST Time):      11:48:26
  test_timestamp_formatted_ist:  2026-10-15 11:48:26 IST
  reporting_timezone:            Asia/Kolkata
  reporting_timezone_label:      IST
  health_status:                 Healthy
  active_issues_count:           11
  url_coverage_pct:              100.0%
```

#### 2. Scheduled Ingestion Verification (06:00:29 UTC Run)
```
Query: SELECT test_run_id, test_timestamp, test_datetime_ist, test_timestamp_formatted_ist 
       FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center` 
       WHERE test_run_id = 'diag_live_pw_20261015_060029'
Result:
  test_run_id:                   diag_live_pw_20261015_060029
  UTC Instant:                   2026-10-15 06:00:29+00:00
  IST Datetime:                  2026-10-15 11:30:29
  IST Formatted:                 2026-10-15 11:30:29 IST
```
*Confirmation*: `2026-10-15 06:00:00 UTC` converts to `2026-10-15 11:30:00 IST` with zero seconds drift.

#### 3. Day Boundary Verification (Midnight Crossing)
```
Query: SELECT test_run_id, test_timestamp, test_datetime_ist, test_date_ist, test_timestamp_formatted_ist 
       FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center` 
       WHERE test_run_id = 'diag_klaticrete_20261015_022206'
Result:
  test_run_id:                   diag_klaticrete_20261015_022206
  UTC Instant:                   2026-10-14 20:52:06+00:00 (UTC calendar day: 2026-10-14)
  IST Datetime:                  2026-10-15 02:22:06
  IST Calendar Date:             2026-10-15 (Correctly shifted to next day)
  IST Formatted:                 2026-10-15 02:22:06 IST
```
*Confirmation*: An audit executed late in the UTC night on October 14th belongs to October 15th in India. The `test_date_ist` field unifies it with the rest of the October 15th diagnostic audits.

#### 4. Issue Register Timeline (`v_issues_and_reliability`)
```
Query: SELECT issue_key, severity, first_seen_ist, last_seen_formatted_ist 
       FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_issues_and_reliability` 
       WHERE issue_key = 'ISSUE-JAVA-9F7C9A7B'
Result:
  issue_key:                     ISSUE-JAVA-9F7C9A7B
  severity:                      high
  first_seen_ist:                2026-10-15 02:22:06
  last_seen_formatted_ist:       2026-10-15 08:45:00 IST
```

---

## 5. Google Sheets Connected Sheets Integration Status

### A. Connector Configuration (Verified from Live UI)
- **Spreadsheet**: `Website_BI_Dashboard`
- **Spreadsheet ID**: `<GOOGLE_SHEET_ID>`
- **Native Timezone**: `GMT+05:30` (`Asia/Kolkata`)
- **Scheduled Refresh Status**: **`ENABLED`**
- **Scheduled Cadence**: **Every 6 hours**
- **Next Automated Refresh Window**: **`15 Oct 16:00 - 17:00 GMT+05:30`**
- **Authenticated Identity**: Amit Desai

### B. Timeline Distinction (Crucial Reporting Separation)

To ensure complete transparency and prevent conflating distinct pipeline operations:

| Milestone | Exact Timestamp | Mechanism | Verification Method |
| :--- | :--- | :--- | :--- |
| **BigQuery View Deployment** | `2026-10-15 13:39:14 IST` | Python script `create_bq_views.py` | Verified live via BigQuery schema & query results. |
| **Latest Diagnostic Website Audit** | `2026-10-15 11:48:26 IST` | Standalone Playwright runner (`diag_live_pw_20261015_061826`) | Verified live via `v_latest_website_health`. |
| **Next Natural Connected Sheets Refresh** | `2026-10-15 16:00 - 17:00 IST` | Google Sheets automated scheduler | Verified via Connected Sheets scheduled refresh config. |

### C. Manual Refresh & Schema Discovery in Connected Sheets

In Google Sheets Connected Sheets:
1. When BigQuery view schemas are updated, Connected Sheets caches the previous column list until a refresh is executed.
2. **To pull the new IST fields immediately without waiting for 16:00 IST**:
   - Open `Website_BI_Dashboard` in the browser.
   - Click the **"Refresh"** button located at the bottom-left of the Connected Sheet tab (or go to `Data > Data connectors > Refresh all`).
   - Connected Sheets will query BigQuery, re-fetch the updated schema, and populate `test_timestamp_formatted_ist`, `test_datetime_ist`, `test_date_ist`, and `test_time_ist`.
3. **To update scorecard cells**:
   - Point the "Latest Audit" scorecard directly to `test_timestamp_formatted_ist` (displays: `2026-10-15 11:48:26 IST`).
   - Point the daily trend charts to `test_date_ist` to ensure proper calendar day bucketing.

---

## 6. Rollback Assessment

- **Rollback Invoked?**: **No**. All 6 views deployed cleanly with exit code 0 and all verification queries returned expected IST values.
- **Rollback Readiness**: If rollback is ever required in the future, [`reports/backup_views_before_ist_deployment.json`](file:///d:/klaticrete/Websitebi/reports/backup_views_before_ist_deployment.json) contains the exact pre-deployment SQL queries. Executing `python scripts/backup_production_views.py --restore` will restore the original views instantaneously.

---

## 7. Final Deliverables Summary

1. [`reports/ist_timezone_audit.md`](file:///d:/klaticrete/Websitebi/reports/ist_timezone_audit.md): End-to-end trace of all timestamp fields, schemas, and root cause diagnosis.
2. [`reports/ist_timezone_implementation.md`](file:///d:/klaticrete/Websitebi/reports/ist_timezone_implementation.md): Canonical time policy specification and view DDL architecture.
3. [`reports/ist_timezone_validation.md`](file:///d:/klaticrete/Websitebi/reports/ist_timezone_validation.md): 10-case validation suite and safety gate evaluation.
4. [`reports/ist_timezone_deployment.md`](file:///d:/klaticrete/Websitebi/reports/ist_timezone_deployment.md): Complete deployment log, live BigQuery read-backs, and Connected Sheets verification.
5. [`reports/ist_all_reports_inventory.md`](file:///d:/klaticrete/Websitebi/reports/ist_all_reports_inventory.md): Full multi-report inventory and categorization.
6. [`reports/ist_all_reports_validation.md`](file:///d:/klaticrete/Websitebi/reports/ist_all_reports_validation.md): Multi-report validation and schema compatibility.
7. [`reports/ist_all_reports_deployment_plan.md`](file:///d:/klaticrete/Websitebi/reports/ist_all_reports_deployment_plan.md): Full deployment plan and raw view DDLs.
8. [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py): Production view deployment script.
9. [`tests/test_timezone_handling.py`](file:///d:/klaticrete/Websitebi/tests/test_timezone_handling.py): 8 automated regression unit tests (all passing).
10. [`scripts/deploy_v_test_runs_ist.py`](file:///d:/klaticrete/Websitebi/scripts/deploy_v_test_runs_ist.py): Dedicated view deployment and verification script.

---

## 8. Deployment & Verification of Dedicated View `v_test_runs_ist`

**Deployment Timestamp**: `2026-10-15 14:27:48 IST` (`08:57:48 UTC`)  
**Deployment Target**: `martech-end-to-end-bi-project.klaticrete_website_bi.v_test_runs_ist`  
**Underlying Source**: `martech-end-to-end-bi-project.klaticrete_website_bi.test_runs` (TABLE)  

### A. Executed DDL SQL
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

### B. Schema Comparison: Source Table vs Deployed View
| Position | Column Name | Source Table Type | Deployed View Type | Status |
| :---: | :--- | :---: | :---: | :---: |
| 1 | `test_run_id` | STRING | STRING | **Preserved (Exact)** |
| 2 | `test_timestamp` | TIMESTAMP (UTC) | TIMESTAMP (UTC) | **Preserved (Exact)** |
| 3 | `tested_url` | STRING | STRING | **Preserved (Exact)** |
| 4 | `final_url` | STRING | STRING | **Preserved (Exact)** |
| 5 | `page_title` | STRING | STRING | **Preserved (Exact)** |
| 6 | `browser_version` | STRING | STRING | **Preserved (Exact)** |
| 7 | `viewport_width` | INTEGER | INTEGER | **Preserved (Exact)** |
| 8 | `viewport_height` | INTEGER | INTEGER | **Preserved (Exact)** |
| 9 | `device_profile` | STRING | STRING | **Preserved (Exact)** |
| 10 | `run_status` | STRING | STRING | **Preserved (Exact)** |
| 11 | `duration_ms` | FLOAT | FLOAT | **Preserved (Exact)** |
| 12 | `console_error_count` | INTEGER | INTEGER | **Preserved (Exact)** |
| 13 | `failed_request_count` | INTEGER | INTEGER | **Preserved (Exact)** |
| 14 | `report_version` | STRING | STRING | **Preserved (Exact)** |
| 15 | `test_datetime_ist` | — | DATETIME | **NEW (IST Local)** |
| 16 | `test_date_ist` | — | DATE | **NEW (IST Date)** |
| 17 | `test_time_ist` | — | TIME | **NEW (IST Time)** |
| 18 | `test_timestamp_formatted_ist` | — | STRING | **NEW (Formatted IST)** |
| 19 | `reporting_timezone` | — | STRING | **NEW (`Asia/Kolkata`)** |
| 20 | `reporting_timezone_label` | — | STRING | **NEW (`IST`)** |

### C. Live Read-Back Verification Results
1. **Row Count Equivalence**:
   - Source table `test_runs`: **15 rows**.
   - Deployed view `v_test_runs_ist`: **15 rows** (100% exact match).
2. **Latest Run Instant**:
   - `test_run_id`: `diag_live_pw_20261015_061826`
   - `test_timestamp` (UTC): `2026-10-15 06:18:26+00:00`
   - `test_timestamp_formatted_ist`: **`2026-10-15 11:48:26 IST`**
3. **Scheduled Ingestion (06:00 UTC Run)**:
   - `test_run_id`: `diag_live_pw_20261015_060029`
   - `test_timestamp` (UTC): `2026-10-15 06:00:29+00:00`
   - `test_timestamp_formatted_ist`: **`2026-10-15 11:30:29 IST`**
4. **Day Boundary Crossing (Midnight Run)**:
   - `test_run_id`: `diag_klaticrete_20261015_022206`
   - `test_timestamp` (UTC): `2026-10-14 20:52:06+00:00` (UTC calendar day: `2026-10-14`)
   - `test_datetime_ist`: `2026-10-15 02:22:06`
   - `test_date_ist`: **`2026-10-15`** (Indian calendar day: correctly shifted to next day)
   - `test_timestamp_formatted_ist`: **`2026-10-15 02:22:06 IST`**

---

## 9. Google Sheets Source-Switch Instructions

To expose the new IST columns in the Connected Sheets tab (`gid=209684859`):

1. Open the spreadsheet: [`https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/edit?gid=209684859`](https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/edit?gid=209684859).
2. At the bottom-left of the Connected Sheet tab, click **Connection settings** (the gear icon or database icon next to "Connected to BigQuery").
3. In the right sidebar, click **Change source** (or click `Data > Data connectors > Connect to BigQuery`).
4. Select Project: `martech-end-to-end-bi-project`, Dataset: `klaticrete_website_bi`.
5. Select View: **`v_test_runs_ist`** (instead of table `test_runs`).
6. Click **Connect / Refresh**.
7. **Verification**:
   - Columns A through N will remain exactly where they were (`test_run_id` to `report_version`).
   - Columns O through T will appear with the new IST fields (`test_datetime_ist`, `test_date_ist`, `test_time_ist`, `test_timestamp_formatted_ist`, etc.).
   - Formulas and charts referencing columns A–N continue working without breakage.

---

## 10. Status of Remaining Raw-Table Report Sources

The following raw storage tables exist in BigQuery and have dedicated reporting view definitions ready in [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py#L251-L318), but have **not yet been deployed** pending confirmation of whether any external reports connect directly to them:

| Raw Table | Deployed Curated View Available? | Dedicated Raw View Prepared | Review Status |
| :--- | :--- | :--- | :--- |
| **`findings`** | Yes: `v_technical_diagnostics` & `v_performance_intelligence` | `v_findings_ist` (Prepared) | **Awaiting Review**: If a sheet connects directly to `findings` table, deploy `v_findings_ist`. |
| **`issue_register`** | Yes: `v_issues_and_reliability` | `v_issue_register_ist` (Prepared) | **Awaiting Review**: If a sheet connects directly to `issue_register` table, deploy `v_issue_register_ist`. |
| **`url_inventory`** | Yes: `v_url_coverage_trends` | `v_url_inventory_ist` (Prepared) | **Awaiting Review**: If a sheet connects directly to `url_inventory` table, deploy `v_url_inventory_ist`. |

