# Canonical Time Policy & IST Implementation Report: Klaticrete Website BI

**Date & Time**: 2026-10-15T13:35:00+05:30 (08:05:00 UTC)  
**Author**: Senior Data Engineer, BigQuery Engineer & BI Reporting Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  

---

## 1. Canonical Time Policy Specification

To ensure unambiguous, robust, and mathematically sound time handling across the entire pipeline without risking data corruption or silent double-conversion, the following canonical policy is codified:

| Dimension | Policy Rule | Justification & Architectural Constraint |
| :--- | :--- | :--- |
| **IANA Timezone** | `Asia/Kolkata` | Canonical IANA time zone identifier recognized by BigQuery, Python, and SQL standards. |
| **Display Label** | `IST` | Clear visual designation on dashboards and reports indicating Indian Standard Time. |
| **UTC Offset** | `+05:30` (constant) | Indian Standard Time has a fixed +05:30 offset with zero Daylight Saving Time (DST) shifts. |
| **Canonical Instants** | UTC `TIMESTAMP` | All physical event instants in underlying BigQuery tables (`test_runs.test_timestamp`, `findings.detected_at`, `issue_register.first_seen_at`, etc.) remain pure UTC `TIMESTAMP` values. |
| **Reporting Derivation**| Explicit SQL Layer | IST reporting fields (`DATETIME`, `DATE`, `TIME`, formatted strings) are derived explicitly in the curated BigQuery views using BigQuery timezone conversion functions. |
| **Calendar Date Grouping**| IST-Local `DATE` | All daily trend analyses, calendar groupings, and date filters MUST use `DATE(timestamp, 'Asia/Kolkata')`, never `DATE(timestamp)`. |
| **System Clocks** | Operating System Invariant | Do not alter Cloud Run container OS timezone or VM clocks. The runtime environment remains standard UTC, ensuring scheduler and logging predictability. |
| **Anti-Patterns Prohibited**| Strict Prohibitions | 1. Never append `Z` to an IST timestamp.<br>2. Never add 5h30m to a timestamp that already represents IST.<br>3. Never re-encode or alter historical rows in raw tables.<br>4. Never parse strings without type guards. |

---

## 2. Curated BigQuery Views — Field-by-Field Implementation

The view definitions in [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py) have been updated to provide non-breaking, backward-compatible IST fields while preserving all existing UTC columns and ordering semantics.

### View 1: `v_website_health_command_center`
Exposes the complete diagnostic test run history with grain of one row per test run.

```sql
SELECT
  r.test_run_id,
  r.test_timestamp,                                                       -- Retained: Canonical UTC TIMESTAMP
  DATETIME(r.test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,         -- NEW: Indian Local DATETIME
  DATE(r.test_timestamp, 'Asia/Kolkata') AS test_date_ist,                 -- NEW: Indian Calendar DATE
  TIME(r.test_timestamp, 'Asia/Kolkata') AS test_time_ist,                 -- NEW: Indian Local TIME
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', r.test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist, -- NEW
  'Asia/Kolkata' AS reporting_timezone,                                   -- NEW: Timezone Identifier
  'IST' AS reporting_timezone_label,                                      -- NEW: Display Label
  -- Freshness & KPI metrics
  GREATEST(0, TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, MINUTE)) AS minutes_since_test,
  GREATEST(0, TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, HOUR)) AS hours_since_test,
  ...
  ROW_NUMBER() OVER(ORDER BY r.test_timestamp DESC) = 1 AS is_latest_run,  -- Evaluated on UTC instant
  ...
```

### View 2: `v_latest_website_health`
Single-row scorecard grain selecting the latest test run.
```sql
SELECT *
FROM `{DATASET_REF}.v_website_health_command_center`
WHERE is_latest_run = TRUE
```
*Inheritance*: Automatically exposes `test_datetime_ist`, `test_date_ist`, `test_time_ist`, `test_timestamp_formatted_ist`, and `reporting_timezone_label`.

### View 3: `v_issues_and_reliability`
Provides issue registry tracking with first-seen, last-seen, and active duration.
```sql
SELECT
  i.issue_key,
  i.title,
  i.category,
  i.severity,
  ...
  i.first_seen_at,                                                        -- Retained: Canonical UTC TIMESTAMP
  DATETIME(i.first_seen_at, 'Asia/Kolkata') AS first_seen_ist,             -- NEW: First seen IST DATETIME
  DATE(i.first_seen_at, 'Asia/Kolkata') AS first_seen_date_ist,             -- NEW: First seen IST DATE
  i.last_seen_at,                                                         -- Retained: Canonical UTC TIMESTAMP
  DATETIME(i.last_seen_at, 'Asia/Kolkata') AS last_seen_ist,               -- NEW: Last seen IST DATETIME
  DATE(i.last_seen_at, 'Asia/Kolkata') AS last_seen_date_ist,               -- NEW: Last seen IST DATE
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', i.last_seen_at, 'Asia/Kolkata') AS last_seen_formatted_ist, -- NEW
  TIMESTAMP_DIFF(i.last_seen_at, i.first_seen_at, DAY) AS days_active,
  i.affected_urls,
  i.owner,
  i.recommended_action,
  i.last_verified_at,                                                     -- Retained: Raw STRING column
  SAFE.DATETIME(SAFE_CAST(i.last_verified_at AS TIMESTAMP), 'Asia/Kolkata') AS last_verified_ist, -- Safe type guard
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `{DATASET_REF}.issue_register` i
```

### View 4: `v_performance_intelligence`
Exposes synthetic performance findings and bottlenecks.
```sql
SELECT
  f.finding_id,
  f.test_run_id,
  f.detected_at,                                                          -- Retained: Canonical UTC TIMESTAMP
  DATETIME(f.detected_at, 'Asia/Kolkata') AS detected_datetime_ist,         -- NEW: IST DATETIME
  DATE(f.detected_at, 'Asia/Kolkata') AS detected_date_ist,                 -- NEW: IST DATE
  TIME(f.detected_at, 'Asia/Kolkata') AS detected_time_ist,                 -- NEW: IST TIME
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata') AS detected_formatted_ist, -- NEW
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label,
  f.url,
  ...
```

### View 5: `v_technical_diagnostics`
Detailed technical diagnostics joining findings with test runs.
```sql
SELECT
  f.finding_id,
  f.test_run_id,
  f.issue_key,
  f.detected_at,                                                          -- Retained: Canonical UTC TIMESTAMP
  DATETIME(f.detected_at, 'Asia/Kolkata') AS detected_datetime_ist,         -- NEW: IST DATETIME
  DATE(f.detected_at, 'Asia/Kolkata') AS detected_date_ist,                 -- NEW: IST DATE
  TIME(f.detected_at, 'Asia/Kolkata') AS detected_time_ist,                 -- NEW: IST TIME
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata') AS detected_formatted_ist, -- NEW
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label,
  ...
```

### View 6: `v_url_coverage_trends`
Audit coverage and recency status across all monitored URLs.
```sql
SELECT
  u.url,
  u.page_type,
  u.priority,
  u.enabled,
  u.test_profile,
  u.owner,
  COALESCE((SELECT MAX(r.test_timestamp) ...), u.last_tested_at) AS last_tested_at, -- Retained: UTC TIMESTAMP
  DATETIME(COALESCE((SELECT MAX(r.test_timestamp) ...), u.last_tested_at), 'Asia/Kolkata') AS last_tested_ist, -- NEW
  DATE(COALESCE((SELECT MAX(r.test_timestamp) ...), u.last_tested_at), 'Asia/Kolkata') AS last_tested_date_ist, -- NEW
  TIME(COALESCE((SELECT MAX(r.test_timestamp) ...), u.last_tested_at), 'Asia/Kolkata') AS last_tested_time_ist, -- NEW
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', COALESCE(...), 'Asia/Kolkata') AS last_tested_formatted_ist,      -- NEW
  ...
  (SELECT MAX(r.test_timestamp) ...) AS latest_test_timestamp,            -- Retained: UTC TIMESTAMP
  DATETIME((SELECT MAX(r.test_timestamp) ...), 'Asia/Kolkata') AS latest_test_datetime_ist,                  -- NEW
  'Asia/Kolkata' AS reporting_timezone,
  'IST' AS reporting_timezone_label
FROM `{DATASET_REF}.url_inventory` u
```

---

## 3. Python Layer Ingestion & Serialization Integrity

1. **Generation (`src/standalone_runner.py`)**:
   - Timestamps are generated using `datetime.now(timezone.utc)`.
   - Formatted as canonical ISO 8601 UTC with trailing `Z`.
2. **Normalization (`src/normalize_report.py`)**:
   - `normalize_timestamp()` parses ISO strings via `datetime.fromisoformat()`.
   - If offset is provided (e.g., `+05:30`), it normalizes to UTC `Z` while recording original timezone in provenance.
   - If naive, assumes UTC and flags `assumed_utc` in provenance.
3. **BigQuery Batch Insertion (`src/bigquery_writer.py`)**:
   - Loads JSON records with ISO UTC strings into BigQuery `TIMESTAMP` columns.
   - Preserves exact physical instants without timezone corruption.

---

## 4. Google Sheets Connected Sheets Integration Strategy

- **Dashboard Target**: `Website_BI_Dashboard` (`<GOOGLE_SHEET_ID>`).
- **Primary Source Fields**: Scorecard cells for "Latest Audit" and "Freshness" can directly reference `test_timestamp_formatted_ist` or `test_datetime_ist` from `v_latest_website_health`.
- **Date Grouping**: Daily chart aggregations reference `test_date_ist` instead of `test_timestamp`, ensuring that runs conducted between 18:30 UTC and 23:59 UTC map to the proper Indian business date.
- **Label Clarity**: All displays feature the explicit `IST` label to prevent ambiguity.
