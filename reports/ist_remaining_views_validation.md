# Validation & Schema Compatibility Assessment: Remaining Dedicated Views

**Date & Time**: 2026-10-15T14:40:00+05:30 (09:10:00 UTC)  
**Author**: Senior Analytics Engineer & Google Cloud BI Reliability Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  

---

## 1. Schema Compatibility & Field Preservation Analysis

For each prepared raw reporting view in [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py#L227-L318), the SQL preserves 100% of the underlying table's columns in their exact physical order and data types, cleanly appending explicit Indian Standard Time (`Asia/Kolkata`) presentation columns at the end:

### A. Prepared View: `v_findings_ist` (Source: `findings`)
- **Preserved Source Columns (1–15)**:
  `finding_id` (STRING), `test_run_id` (STRING), `issue_key` (STRING), `detected_at` (TIMESTAMP UTC), `url` (STRING), `category` (STRING), `severity` (STRING), `title` (STRING), `description` (STRING), `evidence` (STRING), `resource_url` (STRING), `http_status` (STRING), `confidence` (STRING), `suggested_action` (STRING), `source_tool` (STRING).
- **Appended IST Columns (16–21)**:
  - `detected_datetime_ist` (`DATETIME(f.detected_at, 'Asia/Kolkata')`)
  - `detected_date_ist` (`DATE(f.detected_at, 'Asia/Kolkata')`)
  - `detected_time_ist` (`TIME(f.detected_at, 'Asia/Kolkata')`)
  - `detected_formatted_ist` (`FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata')`)
  - `reporting_timezone` (`'Asia/Kolkata'`)
  - `reporting_timezone_label` (`'IST'`)
- **Dry-Run Validation**:
  - Valid SQL: **YES**
  - Bytes Processed: **20,603 bytes**
  - Row Equivalence: **34 rows** (matches raw `findings` table 100%).

---

### B. Prepared View: `v_issue_register_ist` (Source: `issue_register`)
- **Preserved Source Columns (1–12)**:
  `issue_key` (STRING), `title` (STRING), `category` (STRING), `severity` (STRING), `first_seen_at` (TIMESTAMP UTC), `last_seen_at` (TIMESTAMP UTC), `occurrence_count` (INT64), `affected_urls` (STRING), `status` (STRING), `owner` (STRING), `recommended_action` (STRING), `last_verified_at` (STRING).
- **Appended IST Columns (13–19)**:
  - `first_seen_ist` (`DATETIME(i.first_seen_at, 'Asia/Kolkata')`)
  - `first_seen_date_ist` (`DATE(i.first_seen_at, 'Asia/Kolkata')`)
  - `last_seen_ist` (`DATETIME(i.last_seen_at, 'Asia/Kolkata')`)
  - `last_seen_date_ist` (`DATE(i.last_seen_at, 'Asia/Kolkata')`)
  - `last_seen_formatted_ist` (`FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', i.last_seen_at, 'Asia/Kolkata')`)
  - `last_verified_ist` (`SAFE.DATETIME(SAFE_CAST(i.last_verified_at AS TIMESTAMP), 'Asia/Kolkata')` — protected against NULL or string type mismatches)
  - `reporting_timezone` (`'Asia/Kolkata'`)
  - `reporting_timezone_label` (`'IST'`)
- **Dry-Run Validation**:
  - Valid SQL: **YES**
  - Bytes Processed: **3,408 bytes**
  - Row Equivalence: **11 rows** (matches raw `issue_register` table 100%).

---

### C. Prepared View: `v_url_inventory_ist` (Source: `url_inventory`)
- **Preserved Source Columns (1–7)**:
  `url` (STRING), `page_type` (STRING), `priority` (STRING), `enabled` (BOOL), `test_profile` (STRING), `owner` (STRING), `last_tested_at` (TIMESTAMP UTC).
- **Appended IST Columns (8–13)**:
  - `last_tested_ist` (`DATETIME(u.last_tested_at, 'Asia/Kolkata')`)
  - `last_tested_date_ist` (`DATE(u.last_tested_at, 'Asia/Kolkata')`)
  - `last_tested_time_ist` (`TIME(u.last_tested_at, 'Asia/Kolkata')`)
  - `last_tested_formatted_ist` (`FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', u.last_tested_at, 'Asia/Kolkata')`)
  - `reporting_timezone` (`'Asia/Kolkata'`)
  - `reporting_timezone_label` (`'IST'`)
- **Dry-Run Validation**:
  - Valid SQL: **YES**
  - Bytes Processed: **1,494 bytes**
  - Row Equivalence: **5 rows** (matches raw `url_inventory` table 100%).

---

## 2. Curated View vs Dedicated View Decision Matrix

Before deploying additional views, we evaluate whether existing curated views already meet reporting needs:

| Data Domain | Existing Curated View | Prepared Dedicated View | Recommendation | Justification |
| :--- | :--- | :--- | :--- | :--- |
| **Findings** | `v_technical_diagnostics` (24 cols) | `v_findings_ist` (21 cols) | **Use Existing View (`v_technical_diagnostics`)** | `v_technical_diagnostics` contains all 15 raw findings fields, plus joined URL and browser metadata, plus all 6 IST columns. Deploying `v_findings_ist` creates unnecessary duplication unless a sheet strictly rejects joined columns. |
| **Issues** | `v_issues_and_reliability` (24 cols) | `v_issue_register_ist` (19 cols) | **Use Existing View (`v_issues_and_reliability`)** | `v_issues_and_reliability` has the exact same 11 rows and provides critical BI metrics (`days_active`, `is_active`, `observed_in_latest_run`) alongside IST fields. |
| **URL Inventory** | `v_url_coverage_trends` (17 cols) | `v_url_inventory_ist` (13 cols) | **Use Existing View (`v_url_coverage_trends`)** | Static `url_inventory` lacks real-time audit aggregation. `v_url_coverage_trends` calculates true rolling recency and freshness status dynamically. |
| **Test Runs** | `v_website_health_command_center` (35 cols) | `v_test_runs_ist` (20 cols) | **Deployed Dedicated View (`v_test_runs_ist`)** | `v_website_health_command_center` omitted `viewport_width`, `viewport_height`, and `report_version`, and excluded `test_001`. `v_test_runs_ist` was strictly necessary to preserve 100% of the raw table schema for the `test_runs` sheet tab. |

---

## 3. Compatibility Risk Assessment

1. **Risk of Column Index Shifting in Existing Formulas**:
   - If a Connected Sheet tab is updated from raw `test_runs` to `v_test_runs_ist`, columns 1–14 remain identical. Risk is **ZERO**.
   - If a Connected Sheet tab is updated from raw `findings` to `v_technical_diagnostics`, columns 1–15 are present, but extra columns are inserted. If formulas reference columns by letter index (e.g. column P), this could cause an offset. If this risk is present in a user's sheet, `v_findings_ist` provides an exact unshifted option.
2. **Historical Data Safety**:
   - None of the view definitions modify or rewrite physical table records. Canonical UTC instants (`test_timestamp`, `detected_at`, `first_seen_at`, `last_tested_at`) remain immutable.
