# Timezone Validation & Deployment Gate Report: Klaticrete Website BI

**Date & Time**: 2026-10-15T13:40:00+05:30 (08:10:00 UTC)  
**Author**: Senior Data Engineer, BigQuery Engineer & BI Reporting Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  

---

## 1. Validation Results Matrix (Phase 7 Test Cases)

| Test Case | Description | Tested Input / Condition | Actual Evaluated Output | Verdict |
| :---: | :--- | :--- | :--- | :---: |
| **Case 1** | Morning Scheduled Audit | `2026-10-15 06:00:00 UTC` | `2026-10-15 11:30:00 IST` | **PASS** |
| **Case 2** | Afternoon Scheduled Audit | `2026-10-15 12:00:00 UTC` | `2026-10-15 17:30:00 IST` | **PASS** |
| **Case 3** | Midnight Day-Boundary Shift | `2026-10-14 20:52:06 UTC` | Date: `2026-10-15`, Time: `02:22:06 IST` | **PASS** |
| **Case 4** | Repeated Conversion Idempotency | Re-applying IST conversion to IST datetime | Identical instant (`11:30:00 IST`), no double-shift | **PASS** |
| **Case 5** | Deterministic Latest-Run Selection | Latest test run in `v_latest_website_health` | `diag_live_pw_20261015_061826` at `2026-10-15 11:48:26 IST` | **PASS** |
| **Case 6** | Daily IST Grouping | Trend aggregation on `test_date_ist` | 14 runs correctly grouped under `2026-10-15` | **PASS** |
| **Case 7** | Raw Historical Record Safety | Table `test_runs` row counts and min/max | 15 total rows preserved intact; zero rows rewritten | **PASS** |
| **Case 8** | Full Python Test Suite | Pytest execution across all test modules | 32 passed in 11.35s (0 failures, 0 warnings) | **PASS** |
| **Case 9** | Curated Views Query Validity | BigQuery dry-run syntax and schema validation | All 6 curated views valid (bytes processed: 1.4KB - 23.6KB) | **PASS** |
| **Case 10** | Google Sheets Projection Guard | Pre-formatted string & typed date projection | Exposes `test_timestamp_formatted_ist`, eliminating client drift | **PASS** |

---

## 2. Detailed Evidence & Proof Points

### A. Verification of Day Boundary Crossing
```python
# Historical test run diag_klaticrete_20261015_022206:
Stored UTC Timestamp: 2026-10-14 20:52:06+00:00
Converted IST Datetime: 2026-10-15 02:22:06
Converted IST Date: 2026-10-15
Converted IST Time: 02:22:06
Formatted String: '2026-10-15 02:22:06 IST'
```
*Significance*: In UTC, this audit belonged to October 14. In Indian Standard Time, it belongs to October 15. Grouping by `test_date_ist` properly unifies all October 15 Indian audits together.

### B. View Query Dry-Run Validation Evidence
```
v_website_health_command_center : VALID (Dry-Run Bytes: 3,412 bytes)
v_latest_website_health         : VALID (Dry-Run Bytes: 3,412 bytes)
v_issues_and_reliability        : VALID (Dry-Run Bytes: 3,408 bytes)
v_performance_intelligence      : VALID (Dry-Run Bytes: 20,603 bytes)
v_technical_diagnostics         : VALID (Dry-Run Bytes: 23,690 bytes)
v_url_coverage_trends           : VALID (Dry-Run Bytes: 1,494 bytes)
```

### C. Automated Test Suite Execution
```
tests/test_bigquery_writer.py ..                                         [  6%]
tests/test_issue_registry.py ......                                      [ 25%]
tests/test_normalize_report.py .........                                 [ 53%]
tests/test_sheets_writer.py .....                                        [ 68%]
tests/test_standalone_runner.py ..                                       [ 75%]
tests/test_timezone_handling.py ........                                 [100%]
============================= 32 passed in 11.35s =============================
```

---

## 3. Phase 8 — Deployment Gate & Production Rollout Plan

### A. Files Modified
- [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py): Added explicit IST datetime, date, time, and formatted string columns to all 6 curated views.
- [`tests/test_timezone_handling.py`](file:///d:/klaticrete/Websitebi/tests/test_timezone_handling.py): Added 8 comprehensive unit tests for UTC-to-IST conversion, day boundary shifts, idempotency, and serialization round-trips.
- [`scripts/validate_timezone_cases.py`](file:///d:/klaticrete/Websitebi/scripts/validate_timezone_cases.py): Added automated Phase 7 validation harness.

### B. Backward Compatibility Guarantee
- Existing columns (e.g. `test_timestamp`, `detected_at`, `first_seen_at`, `last_seen_at`, `last_tested_at`, `is_latest_run`) remain in their exact positions and original data types (`TIMESTAMP`).
- Downstream tools, existing queries, and existing Connected Sheets scorecards referencing `test_timestamp` will continue functioning without interruption.
- New columns (`test_datetime_ist`, `test_date_ist`, `test_time_ist`, `test_timestamp_formatted_ist`, `reporting_timezone`, `reporting_timezone_label`) are additive.

### C. Deployment Execution Plan
1. Upon user approval, execute `.venv\Scripts\python src/create_bq_views.py`.
2. This runs standard `CREATE OR REPLACE VIEW` statements in BigQuery dataset `klaticrete_website_bi` for:
   - `v_website_health_command_center`
   - `v_latest_website_health`
   - `v_issues_and_reliability`
   - `v_performance_intelligence`
   - `v_technical_diagnostics`
   - `v_url_coverage_trends`
3. Execute `scripts/inspect_bq.py` to confirm that live views reflect the updated schemas and row counts.
4. Refresh Connected Sheets data sources in `Website_BI_Dashboard` (`<GOOGLE_SHEET_ID>`).

### D. Rollback Plan
If any unforeseen issue arises:
- View definitions can be reverted instantly by re-applying the previous DDL stored in Git history.
- Underlying tables (`test_runs`, `findings`, `issue_register`, `url_inventory`) are never modified or rewritten, ensuring 100% data preservation and instantaneous zero-risk rollback.
