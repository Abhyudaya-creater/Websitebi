# Multi-Report IST Validation & Compatibility Assessment

**Date & Time**: 2026-10-15T14:25:00+05:30 (08:55:00 UTC)  
**Author**: Senior Data Engineer, BigQuery Engineer & BI Reporting Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**BigQuery Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  

---

## 1. Validation Matrix Across All Reporting Sources

| Reporting Source | Source Type | Row Count | Target Grain | Original Instant Preserved | IST Conversion Accuracy | Date Boundary Correctness |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| **`v_test_runs_ist`** (Proposed) | `VIEW` | 15 rows | 1 row per test run (100% table equivalence) | **PASS** (`test_timestamp` retained) | **PASS** (`11:30:29 IST` for 06:00:29 UTC) | **PASS** (`2026-10-15` for 20:52 UTC Oct 14) |
| **`v_website_health_command_center`** | `VIEW` | 14 rows | 1 row per live run (excludes `test_001`) | **PASS** (`test_timestamp` retained) | **PASS** (`11:30:29 IST` for 06:00:29 UTC) | **PASS** (`2026-10-15` for 20:52 UTC Oct 14) |
| **`v_latest_website_health`** | `VIEW` | 1 row | Single latest scorecard row | **PASS** (`test_timestamp` retained) | **PASS** (`11:48:26 IST` for latest run) | **PASS** (Current Indian date `2026-10-15`) |
| **`v_findings_ist`** (Proposed) | `VIEW` | 34 rows | 1 row per diagnostic finding | **PASS** (`detected_at` retained) | **PASS** (`detected_datetime_ist` accurate) | **PASS** (`detected_date_ist` accurate) |
| **`v_technical_diagnostics`** | `VIEW` | 34 rows | Findings joined with test runs | **PASS** (`detected_at` retained) | **PASS** (`detected_datetime_ist` accurate) | **PASS** (`detected_date_ist` accurate) |
| **`v_issues_and_reliability`** | `VIEW` | 11 rows | 1 row per tracked issue | **PASS** (`first_seen_at`, `last_seen_at`) | **PASS** (`first_seen_ist`, `last_seen_formatted_ist`) | **PASS** (`first_seen_date_ist` accurate) |
| **`v_issue_register_ist`** (Proposed) | `VIEW` | 11 rows | 1 row per tracked issue (12 raw cols + 8 IST) | **PASS** (`first_seen_at`, `last_seen_at`) | **PASS** (`first_seen_ist`, `last_seen_formatted_ist`) | **PASS** (`first_seen_date_ist` accurate) |
| **`v_performance_intelligence`** | `VIEW` | 4 rows | Performance category findings | **PASS** (`detected_at` retained) | **PASS** (`detected_datetime_ist` accurate) | **PASS** (`detected_date_ist` accurate) |
| **`v_url_coverage_trends`** | `VIEW` | 5 rows | 1 row per inventory URL | **PASS** (`last_tested_at` retained) | **PASS** (`last_tested_ist` accurate) | **PASS** (`last_tested_date_ist` accurate) |
| **`v_url_inventory_ist`** (Proposed) | `VIEW` | 5 rows | 1 row per inventory URL (7 raw cols + 6 IST) | **PASS** (`last_tested_at` retained) | **PASS** (`last_tested_ist` accurate) | **PASS** (`last_tested_date_ist` accurate) |

---

## 2. Specific Test Case Evidence

### Case 1: Scheduled Run Instant Verification (`2026-10-15 06:00:29 UTC`)
- **Query Evaluated**:
  ```sql
  SELECT test_run_id, test_timestamp, test_datetime_ist, test_timestamp_formatted_ist
  FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center`
  WHERE test_run_id = 'diag_live_pw_20261015_060029'
  ```
- **Output**:
  - `test_timestamp`: `2026-10-15 06:00:29+00:00` (UTC)
  - `test_datetime_ist`: `2026-10-15 11:30:29`
  - `test_timestamp_formatted_ist`: **`2026-10-15 11:30:29 IST`**
- **Verdict**: **100% Exact Mathematical Match**.

### Case 2: Afternoon Instant Verification (`2026-10-15 12:00:00 UTC`)
- **Evaluation**: `2026-10-15 12:00:00 UTC + 05:30` → `2026-10-15 17:30:00 IST` (5:30 PM IST).
- **Unit Test**: Tested and passed in `tests/test_timezone_handling.py::test_utc_to_ist_conversion_afternoon`.
- **Verdict**: **PASS**.

### Case 3: Midnight Boundary Crossing (`2026-10-14 20:52:06 UTC`)
- **Query Evaluated**:
  ```sql
  SELECT test_run_id, test_timestamp, test_datetime_ist, test_date_ist, test_timestamp_formatted_ist
  FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center`
  WHERE test_run_id = 'diag_klaticrete_20261015_022206'
  ```
- **Output**:
  - `test_timestamp`: `2026-10-14 20:52:06+00:00` (Calendar date in UTC: `2026-10-14`)
  - `test_datetime_ist`: `2026-10-15 02:22:06`
  - `test_date_ist`: **`2026-10-15`** (Calendar date in IST properly advanced to next calendar day)
  - `test_timestamp_formatted_ist`: **`2026-10-15 02:22:06 IST`**
- **Verdict**: **PASS**. Eliminates the prior defect where late-night Indian runs were grouped into the previous day.

### Case 4: Repeated Conversion Idempotency
- **Evaluation**: Re-applying `astimezone(IST)` to an already converted IST timestamp yields an identical datetime without a second +05:30 offset shift.
- **Unit Test**: Tested and passed in `tests/test_timezone_handling.py::test_repeated_conversion_idempotency`.
- **Verdict**: **PASS**.

### Case 5: Latest-Run Selection & Ordering
- **Query Evaluated**:
  ```sql
  SELECT test_run_id, test_timestamp, test_timestamp_formatted_ist, is_latest_run
  FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_latest_website_health`
  ```
- **Output**:
  - `test_run_id`: `diag_live_pw_20261015_061826`
  - `test_timestamp_formatted_ist`: **`2026-10-15 11:48:26 IST`**
  - `is_latest_run`: `TRUE`
- **Verdict**: **PASS**. Evaluated strictly on canonical UTC instant, preventing sort order instability.

### Case 6: Daily IST Grouping
- **Query Evaluated**:
  ```sql
  SELECT test_date_ist, COUNT(1) AS runs_count
  FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center`
  GROUP BY test_date_ist
  ```
- **Output**:
  - `test_date_ist`: `2026-10-15` → `14 runs`
- **Verdict**: **PASS**. All 14 diagnostic runs executed on October 15 in Indian time are unified under `2026-10-15`.

---

## 3. Schema & Column Order Integrity Check

For the raw `test_runs` sheet connection, the proposed dedicated view `v_test_runs_ist` guarantees:
1. **Identical Column Prefix**: Columns 1 through 14 match the existing `test_runs` physical table column names, types, and sequence exactly:
   - `test_run_id`, `test_timestamp`, `tested_url`, `final_url`, `page_title`, `browser_version`, `viewport_width`, `viewport_height`, `device_profile`, `run_status`, `duration_ms`, `console_error_count`, `failed_request_count`, `report_version`.
2. **Non-Disruptive IST Append**: Columns 15 through 20 provide the new IST fields at the end of the schema:
   - `test_datetime_ist`, `test_date_ist`, `test_time_ist`, `test_timestamp_formatted_ist`, `reporting_timezone`, `reporting_timezone_label`.
3. **Existing Formulas Protected**: Spreadsheet formulas referencing columns A through N (e.g. `tested_url` in column C, `run_status` in column J, `duration_ms` in column K) will not experience offset shifts.

---

## 4. Automated Regression Suite Results

```
tests\test_bigquery_writer.py ..                                         [  6%]
tests\test_issue_registry.py ......                                      [ 25%]
tests\test_normalize_report.py .........                                 [ 53%]
tests\test_sheets_writer.py .....                                        [ 68%]
tests\test_standalone_runner.py ..                                       [ 75%]
tests\test_timezone_handling.py ........                                 [100%]
============================= 32 passed in 10.07s =============================
```
- Total test cases: 32
- Passing: 32 (100%)
- Failures: 0
- Skipped: 0
- Warnings: 0
