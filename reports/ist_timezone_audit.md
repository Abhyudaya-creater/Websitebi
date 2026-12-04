# End-to-End Timezone and Timestamp Audit Report: Klaticrete Website BI

**Date & Time**: 2026-10-15T13:25:00+05:30 (07:55:00 UTC)  
**Author**: Senior Data Engineer, BigQuery Engineer & BI Reporting Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  
**Reporting Target Timezone**: `Asia/Kolkata` (Indian Standard Time, `+05:30`, label: `IST`)  

---

## 1. Executive Summary & Problem Diagnosis

### Root Cause of UTC Display
The Klaticrete Website BI pipeline was originally architected with strict UTC instant recording across Playwright telemetry, Python normalization, BigQuery tables, and curated views.
1. **Telemetry Generation**: `src/standalone_runner.py` captures audit timestamps using `datetime.now(timezone.utc)`, formatted as ISO 8601 strings with a trailing `Z` (e.g., `2026-10-15T06:00:29Z`).
2. **Normalization & Ingestion**: `src/normalize_report.py` and `src/bigquery_writer.py` load these ISO 8601 UTC strings directly into BigQuery `TIMESTAMP` columns.
3. **Curated BigQuery Views**: The six production views (`v_website_health_command_center`, `v_latest_website_health`, `v_issues_and_reliability`, `v_performance_intelligence`, `v_technical_diagnostics`, and `v_url_coverage_trends`) selected raw `TIMESTAMP` columns without explicit timezone conversion (`DATETIME(..., 'Asia/Kolkata')`).
4. **Google Sheets / Connected Sheets**: Connected Sheets queries these views and renders BigQuery `TIMESTAMP` fields in UTC (or passes raw instants without client-side timezone offset), displaying UTC audit dates and times to Indian stakeholders.

### Impact of UTC Representation on Indian Stakeholders
- **Day-Boundary Discrepancies**: Audits occurring between 18:30 UTC and 23:59 UTC occur on the next calendar day in India (+05:30). For example, historical test run `diag_klaticrete_20261015_022206` was recorded at `2026-10-14 20:52:06 UTC`. In UTC, it displays as October 14th; in Indian Standard Time, it was executed on **October 15th at 02:22:06 AM IST**.
- **Time Shift Confusion**: The 6-hour automated Cloud Scheduler runs (00:00, 06:00, 12:00, 18:00 UTC) appeared on dashboards as 00:00, 06:00, 12:00, 18:00 instead of their true Indian business times: **05:30 AM, 11:30 AM, 05:30 PM, and 11:30 PM IST**.
- **Trend Grouping Mismatch**: Daily date partitioning or aggregations using `DATE(test_timestamp)` grouped late-night runs into the previous UTC day rather than the Indian business day.

---

## 2. Inventory of Timestamp Fields Across Pipeline Layers

| Pipeline Layer | Module / Component | Field Name | Data Type in Layer | Provenance / Semantics |
| :--- | :--- | :--- | :--- | :--- |
| **Telemetry** | `src/standalone_runner.py` | `test_timestamp` | Python string (`%Y-%m-%dT%H:%M:%SZ`) | Timezone-aware UTC instant generated via `datetime.now(timezone.utc)`. |
| **Telemetry** | `src/standalone_runner.py` | `test_run_id` | Python string | Identifier embedding UTC timestamp `diag_live_pw_%Y%m%d_%H%M%S` (or local timestamp in historical runs `diag_klaticrete_%Y%m%d_%H%M%S`). |
| **Telemetry** | `src/standalone_runner.py` | `duration_ms` | Float64 / milliseconds | Monotonic duration measured via `time.perf_counter()`. Not a calendar instant. |
| **Normalization** | `src/normalize_report.py` | `TestRunRecord.test_timestamp` | Python string (`%Y-%m-%dT%H:%M:%SZ`) | Normalized UTC string produced by `normalize_timestamp()`. |
| **Normalization** | `src/normalize_report.py` | `FindingRecord.detected_at` | Python string (`%Y-%m-%dT%H:%M:%SZ`) | Normalized UTC string inherited from `test_timestamp`. |
| **Issue Registry** | `src/issue_registry.py` | `IssueRecord.first_seen_at` | Python string (`%Y-%m-%dT%H:%M:%SZ`) | UTC timestamp of earliest finding occurrence. |
| **Issue Registry** | `src/issue_registry.py` | `IssueRecord.last_seen_at` | Python string (`%Y-%m-%dT%H:%M:%SZ`) | UTC timestamp of most recent finding occurrence. |
| **Issue Registry** | `src/issue_registry.py` | `IssueRecord.last_verified_at` | Python string (or empty `""`) | Optional UTC verification timestamp. |
| **URL Inventory** | `src/issue_registry.py` | `URLInventoryRecord.last_tested_at`| Python string (or empty `""`) | UTC timestamp of last completed audit for the URL. |
| **BigQuery Table** | `test_runs` | `test_timestamp` | BigQuery `TIMESTAMP` (`REQUIRED`) | Canonical UTC instant; table partitioned by `DAY(test_timestamp)`. |
| **BigQuery Table** | `findings` | `detected_at` | BigQuery `TIMESTAMP` (`REQUIRED`) | Canonical UTC instant; table partitioned by `DAY(detected_at)`. |
| **BigQuery Table** | `issue_register` | `first_seen_at` | BigQuery `TIMESTAMP` (`NULLABLE`) | Canonical UTC instant. |
| **BigQuery Table** | `issue_register` | `last_seen_at` | BigQuery `TIMESTAMP` (`NULLABLE`) | Canonical UTC instant. |
| **BigQuery Table** | `issue_register` | `last_verified_at` | BigQuery `STRING` (`NULLABLE`) | **Important Schema Finding**: Currently stored as `STRING` in BigQuery schema, not `TIMESTAMP`. All existing rows are `NULL`. |
| **BigQuery Table** | `url_inventory` | `last_tested_at` | BigQuery `TIMESTAMP` (`NULLABLE`) | Canonical UTC instant. |
| **Cloud Scheduler**| `klaticrete-bi-scheduled-audit` | Job trigger | Cron expression `0 */6 * * *` | Cloud Scheduler cron evaluated in UTC. |
| **Cloud Run** | `klaticrete-diagnostic-job` | Execution timestamp | Cloud Logging timestamp | Managed GCP platform timestamp in UTC. |

---

## 3. BigQuery Storage & Schema Audit

Live schema inspection of dataset `martech-end-to-end-bi-project.klaticrete_website_bi` confirms:

```
Table: test_runs
  - test_run_id        STRING      REQUIRED
  - test_timestamp     TIMESTAMP   REQUIRED  (DAY Partitioning Column)
  - run_status         STRING      NULLABLE
  - duration_ms        FLOAT64     NULLABLE

Table: findings
  - finding_id         STRING      REQUIRED
  - test_run_id        STRING      REQUIRED
  - issue_key          STRING      REQUIRED
  - detected_at        TIMESTAMP   REQUIRED  (DAY Partitioning Column)
  - category           STRING      NULLABLE
  - severity           STRING      NULLABLE

Table: issue_register
  - issue_key          STRING      REQUIRED
  - title              STRING      NULLABLE
  - category           STRING      NULLABLE
  - severity           STRING      NULLABLE
  - first_seen_at      TIMESTAMP   NULLABLE
  - last_seen_at       TIMESTAMP   NULLABLE
  - occurrence_count   INT64       NULLABLE
  - affected_urls      STRING      NULLABLE
  - status             STRING      NULLABLE
  - owner              STRING      NULLABLE
  - recommended_action STRING      NULLABLE
  - last_verified_at   STRING      NULLABLE  <-- Note: STRING type in BigQuery!

Table: url_inventory
  - url                STRING      REQUIRED
  - page_type          STRING      NULLABLE
  - priority           STRING      NULLABLE
  - enabled            BOOL        NULLABLE
  - test_profile       STRING      NULLABLE
  - owner              STRING      NULLABLE
  - last_tested_at     TIMESTAMP   NULLABLE
```

### Critical Type Differentiation
- `test_runs.test_timestamp`, `findings.detected_at`, `issue_register.first_seen_at`, `issue_register.last_seen_at`, and `url_inventory.last_tested_at` are true BigQuery `TIMESTAMP` fields. They store instants as absolute Unix microseconds in UTC.
- `issue_register.last_verified_at` is a **`STRING`** column. Directly wrapping `DATETIME(i.last_verified_at, 'Asia/Kolkata')` on it would cause a BigQuery syntax/type error. Safe handling requires `SAFE.DATETIME(SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%SZ', i.last_verified_at), 'Asia/Kolkata')` or `SAFE.DATETIME(SAFE_CAST(i.last_verified_at AS TIMESTAMP), 'Asia/Kolkata')`.

---

## 4. Verification of Live Historical Records

A comprehensive query of existing rows in `test_runs` confirms the exact relationship between stored UTC timestamps and Indian Standard Time:

| Test Run ID | Stored BigQuery UTC `TIMESTAMP` | Converted IST `DATETIME` | Converted IST `DATE` | Converted IST `TIME` | Indian Calendar Day Match |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `diag_live_pw_20261015_061826` | `2026-10-15 06:18:26 UTC` | `2026-10-15 11:48:26` | `2026-10-15` | `11:48:26` | Same Day |
| `diag_live_pw_20261015_061513` | `2026-10-15 06:15:13 UTC` | `2026-10-15 11:45:13` | `2026-10-15` | `11:45:13` | Same Day |
| `diag_live_pw_20261015_060029` | `2026-10-15 06:00:29 UTC` | `2026-10-15 11:30:29` | `2026-10-15` | `11:30:29` | Same Day (06:00 UTC Scheduled) |
| `diag_live_pw_20261015_051710` | `2026-10-15 05:17:10 UTC` | `2026-10-15 10:47:10` | `2026-10-15` | `10:47:10` | Same Day |
| `diag_live_pw_20261015_041209` | `2026-10-15 04:12:09 UTC` | `2026-10-15 09:42:09` | `2026-10-15` | `09:42:09` | Same Day |
| `diag_klaticrete_run_live_002` | `2026-10-15 03:15:00 UTC` | `2026-10-15 08:45:00` | `2026-10-15` | `08:45:00` | Same Day |
| `diag_klaticrete_20261015_022206` | `2026-10-14 20:52:06 UTC` | `2026-10-15 02:22:06` | `2026-10-15` | `02:22:06` | **Day Shift: Oct 14 UTC -> Oct 15 IST** |

### Proof of Day Boundary Shift
Test run `diag_klaticrete_20261015_022206` proves the exact day-shift phenomenon:
- The run ID generated in India reflects `2026-10-15 02:22:06 AM`.
- Stored UTC instant is `2026-10-14 20:52:06 UTC`.
- In UTC, `DATE(test_timestamp)` produces `2026-10-14`.
- In IST, `DATE(test_timestamp, 'Asia/Kolkata')` correctly produces `2026-10-15`.

---

## 5. Curated Views Audit

Audit of the six existing curated views in `src/create_bq_views.py`:

1. **`v_website_health_command_center`**:
   - Selects `r.test_timestamp`.
   - Computes freshness: `TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, MINUTE)` (duration calculation is invariant to timezone display, but timestamps displayed are UTC).
   - URL coverage: `r2.test_timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)`. This rolling 24-hour interval is valid across timezones.
   - Latest-run ordering: `ROW_NUMBER() OVER(ORDER BY r.test_timestamp DESC) = 1`. Uses canonical UTC instant correctly.
   - **Gap**: Lacks IST datetime, date, time, and formatted string columns.

2. **`v_latest_website_health`**:
   - Performs `SELECT * FROM v_website_health_command_center WHERE is_latest_run = TRUE`.
   - Inherits all columns from `v_website_health_command_center`.
   - **Gap**: Displays latest audit instant in UTC.

3. **`v_issues_and_reliability`**:
   - Selects `i.first_seen_at`, `i.last_seen_at`, `i.last_verified_at`.
   - Computes `TIMESTAMP_DIFF(i.last_seen_at, i.first_seen_at, DAY) AS days_active`.
   - **Gap**: Displays first-seen and last-seen in UTC without IST equivalents.

4. **`v_performance_intelligence`**:
   - Selects `f.detected_at`.
   - **Gap**: Displays finding detection time in UTC.

5. **`v_technical_diagnostics`**:
   - Joins `findings` and `test_runs` on `test_run_id`.
   - Selects `f.detected_at`.
   - **Gap**: Displays finding detection time in UTC.

6. **`v_url_coverage_trends`**:
   - Selects `COALESCE((SELECT MAX(r.test_timestamp) ...), u.last_tested_at) AS last_tested_at`.
   - Selects `(SELECT MAX(r.test_timestamp) ...) AS latest_test_timestamp`.
   - Evaluates freshness thresholds: `<= 24` hours, `<= 7` days.
   - **Gap**: Displays `last_tested_at` and `latest_test_timestamp` in UTC without IST equivalents.

---

## 6. Google Sheets Connected Sheets & Dashboard Audit

- **Spreadsheet ID**: `<GOOGLE_SHEET_ID>`
- **Connected Sheets Data Sources**: Connect directly to curated views (`v_latest_website_health`, `v_website_health_command_center`, `v_issues_and_reliability`).
- **Display Behavior**: Connected Sheets extracts column values from BigQuery view schema. When BigQuery exposes a `TIMESTAMP` column, Connected Sheets formats it using the spreadsheet's default or raw UTC value without performing timezone conversion.
- **Reporting Limitation**: Google Sheets native formulas (`TEXT`, etc.) on raw timestamps do not reliably handle timezone conversion without explicit conversion in the data source.
- **Solution Strategy**: By exposing explicit `DATETIME(..., 'Asia/Kolkata')`, `DATE(..., 'Asia/Kolkata')`, `TIME(..., 'Asia/Kolkata')`, and `FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', ..., 'Asia/Kolkata')` columns in the BigQuery views, Connected Sheets and dashboard scorecards can bind directly to pre-formatted Indian date and time fields without brittle spreadsheet formula logic.

---

## 7. Cloud Scheduler & Cloud Run Execution Representation

- **Cloud Scheduler Job**: `klaticrete-bi-scheduled-audit`
  - Cron: `0 */6 * * *`
  - Target: `https://us-central1-run.googleapis.com/v2/projects/martech-end-to-end-bi-project/locations/us-central1/jobs/klaticrete-diagnostic-job:run`
  - Schedule evaluated by Google Cloud Scheduler in UTC.
- **Trigger Alignment Table**:

| Scheduler UTC Execution | Indian Standard Time (IST) | Business Context in India |
| :---: | :---: | :--- |
| `00:00:00 UTC` | `05:30:00 IST` | Early morning pre-business health check |
| `06:00:00 UTC` | `11:30:00 IST` | Mid-morning peak business traffic audit |
| `12:00:00 UTC` | `17:30:00 IST` | End-of-business day audit |
| `18:00:00 UTC` | `23:30:00 IST` | Nightly maintenance audit |

- **Cloud Run Environment**: Executes in `us-central1` using container image `diagnostic-runner:v1`. The container operating system runs with UTC system clock.
- **Governing Rule**: Do not modify container OS clock or Cloud Scheduler UTC cadence. Instead, handle timezone conversion explicitly at the reporting view layer.

---

## 8. Summary of Confirmed Facts vs Assumptions

### Confirmed Facts
1. All 4 underlying BigQuery tables use UTC `TIMESTAMP` for real instants, except `issue_register.last_verified_at` which is a `STRING` column (currently NULL).
2. `standalone_runner.py` creates timezone-aware UTC datetimes (`datetime.now(timezone.utc)`).
3. BigQuery SQL functions `DATETIME(ts, 'Asia/Kolkata')`, `DATE(ts, 'Asia/Kolkata')`, and `TIME(ts, 'Asia/Kolkata')` correctly shift UTC instants by +05:30 without daylight savings shifts (IST does not observe DST).
4. Run `diag_klaticrete_20261015_022206` executed at `2026-10-14 20:52:06 UTC` correctly converts to `2026-10-15 02:22:06 IST`, shifting the calendar date from Oct 14 to Oct 15.
5. All 24 unit and integration tests currently pass.

### Explicit Non-Assumptions
- We do not assume that historical strings in `last_verified_at` are UTC without parsing validation.
- We do not assume that Connected Sheets will auto-convert UTC `TIMESTAMP` fields to local time.
- We do not alter any raw BigQuery tables or historical data.
