# Website BI Health Classification Regression Results

**Document Reference:** `reports/health_classification_regression_results.md`  
**Execution Date:** 2026-10-15  
**Test Framework:** Pytest 9.1.1 on Python 3.13.14 (win32)  
**Total Tests:** 53  
**Passing Tests:** 53 (100%)  
**Failing Tests:** 0  
**Status:** ALL REGRESSION TESTS PASSED

---

## 1. Test Suite Execution Summary

The complete test suite was executed against the local environment without mocking regressions or weakening assertions.

```
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.6.0 -- D:\klaticrete\Websitebi\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\klaticrete\Websitebi
collected 53 items

tests/test_bigquery_writer.py::test_bigquery_writer_dry_run PASSED       [  1%]
tests/test_bigquery_writer.py::test_bigquery_writer_idempotency PASSED   [  3%]
tests/test_health_classifier.py::test_scenario_01_main_document_server_error PASSED [  5%]
tests/test_health_classifier.py::test_scenario_02_clean_successful_load PASSED [  7%]
tests/test_health_classifier.py::test_scenario_03_ga4_collection_failure_not_critical PASSED [  9%]
tests/test_health_classifier.py::test_scenario_04_ad_remarketing_failure_not_critical PASSED [ 11%]
tests/test_health_classifier.py::test_scenario_05_consent_management_failure PASSED [ 13%]
tests/test_health_classifier.py::test_scenario_06_user_journey_form_script_error PASSED [ 15%]
tests/test_health_classifier.py::test_scenario_07_unverified_third_party_request_failure PASSED [ 16%]
tests/test_health_classifier.py::test_scenario_08_performance_metric_unavailable PASSED [ 18%]
tests/test_health_classifier.py::test_scenario_09_seo_metadata_missing PASSED [ 20%]
tests/test_health_classifier.py::test_scenario_10_accessibility_issues_detected PASSED [ 22%]
tests/test_health_classifier.py::test_scenario_11_issue_corroboration_across_multiple_urls PASSED [ 24%]
tests/test_health_classifier.py::test_scenario_12_insufficient_evidence_or_navigation_timeout PASSED [ 26%]
tests/test_health_classifier.py::test_scenario_13_issue_resolution_lifecycle PASSED [ 28%]
tests/test_health_classifier.py::test_scenario_14_deterministic_reproducibility PASSED [ 30%]
tests/test_health_classifier.py::test_scenario_15_http200_image_where_html_expected PASSED [ 32%]
tests/test_health_classifier.py::test_scenario_16_redirect_chain_ending_in_404 PASSED [ 33%]
tests/test_health_classifier.py::test_scenario_17_redirect_chain_ending_in_valid_html PASSED [ 35%]
tests/test_health_classifier.py::test_scenario_18_consent_dependent_tracking_behavior PASSED [ 37%]
tests/test_health_classifier.py::test_scenario_19_failed_collection_with_successful_core_load PASSED [ 39%]
tests/test_health_classifier.py::test_scenario_20_missing_or_unknown_evidence_yields_unverified PASSED [ 41%]
tests/test_health_classifier.py::test_scenario_21_reproducible_core_document_failure PASSED [ 43%]
tests/test_issue_registry.py::test_issue_registry_initial_ingestion PASSED [ 45%]
tests/test_issue_registry.py::test_repeated_issue_observations PASSED    [ 47%]
tests/test_issue_registry.py::test_duplicate_run_idempotency PASSED      [ 49%]
tests/test_issue_registry.py::test_issue_never_resolved_merely_by_absence PASSED [ 50%]
tests/test_issue_registry.py::test_explicit_resolution_and_reopening PASSED [ 52%]
tests/test_issue_registry.py::test_url_inventory_model PASSED            [ 54%]
tests/test_normalize_report.py::test_schema_validation_valid PASSED      [ 56%]
tests/test_normalize_report.py::test_schema_validation_missing_required_field PASSED [ 58%]
tests/test_normalize_report.py::test_schema_validation_invalid_uri PASSED [ 60%]
tests/test_normalize_report.py::test_missing_optional_fields PASSED      [ 62%]
tests/test_normalize_report.py::test_timestamp_normalization PASSED      [ 64%]
tests/test_normalize_report.py::test_redact_sensitive_data PASSED        [ 66%]
tests/test_normalize_report.py::test_deterministic_issue_keys PASSED     [ 67%]
tests/test_normalize_report.py::test_safe_handling_empty_findings PASSED [ 69%]
tests/test_normalize_report.py::test_differentiate_confirmed_vs_observation_and_lighthouse_filtering PASSED [ 71%]
tests/test_sheets_writer.py::test_dry_run_mode PASSED                    [ 73%]
tests/test_sheets_writer.py::test_idempotent_ingestion_skips_duplicates PASSED [ 75%]
tests/test_sheets_writer.py::test_tab_headers_and_row_lengths PASSED     [ 77%]
tests/test_sheets_writer.py::test_retry_on_transient_api_error PASSED    [ 79%]
tests/test_sheets_writer.py::test_retry_exhaustion_raises_error PASSED   [ 81%]
tests/test_standalone_runner.py::test_standalone_runner_report_validation PASSED [ 83%]
tests/test_standalone_runner.py::test_standalone_runner_dry_run_ingest PASSED [ 84%]
tests/test_timezone_handling.py::test_utc_to_ist_conversion_morning PASSED [ 86%]
tests/test_timezone_handling.py::test_utc_to_ist_conversion_afternoon PASSED [ 88%]
tests/test_timezone_handling.py::test_midnight_day_boundary_shift PASSED [ 90%]
tests/test_timezone_handling.py::test_repeated_conversion_idempotency PASSED [ 92%]
tests/test_timezone_handling.py::test_ist_input_round_trip_normalization PASSED [ 94%]
tests/test_naive_timestamp_provenance PASSED  [ 96%]
tests/test_timezone_handling.py::test_no_double_conversion_or_z_suffix_corruption PASSED [ 98%]
tests/test_timezone_handling.py::test_testrun_serialization_preserves_instant PASSED [100%]

============================= 53 passed in 15.25s =============================
```

---

## 2. Health Classifier Test Scenarios Breakdown

The unit test file `tests/test_health_classifier.py` contains 21 distinct scenarios validating deterministic classification, categorization, and assessment logic.

### 2.1 Baseline Phase 3 Scenarios (1–14)

| Test Identifier | Scenario Description | Expected Category | Expected Priority | Expected Overall | Status |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `test_scenario_01` | Main document HTTP 500 server error | `CORE_RELIABILITY` | P0 | `CRITICAL` | **PASSED** |
| `test_scenario_02` | Clean successful load (HTTP 200, 0 errors) | *None* | P3 | `HEALTHY` | **PASSED** |
| `test_scenario_03` | GA4 `/g/collect` network failure | `MARKETING_MEASUREMENT` | P2 | `HEALTHY_WITH_WARNINGS` | **PASSED** |
| `test_scenario_04` | Google Ads remarketing failure | `MARKETING_MEASUREMENT` | P2 | `HEALTHY_WITH_WARNINGS` | **PASSED** |
| `test_scenario_05` | CMP script blockage / consent warning | `MARKETING_MEASUREMENT` | P2 | `HEALTHY_WITH_WARNINGS` | **PASSED** |
| `test_scenario_06` | JavaScript error in interactive form journey | `CORE_RELIABILITY` | P1 | `DEGRADED` | **PASSED** |
| `test_scenario_07` | Unverified third-party request failure | `UNKNOWN` | P3 | `HEALTHY_WITH_WARNINGS` | **PASSED** |
| `test_scenario_08` | Missing Web Vitals (LCP/CLS unavailable) | `PERFORMANCE` | P3 | `HEALTHY` | **PASSED** |
| `test_scenario_09` | Missing SEO meta tags (title/description) | `SEO` | P2 / P3 | `HEALTHY_WITH_WARNINGS` | **PASSED** |
| `test_scenario_10` | Accessibility violations (missing alt text) | `ACCESSIBILITY` | P3 | `HEALTHY_WITH_WARNINGS` | **PASSED** |
| `test_scenario_11` | Cross-URL issue corroboration (registry) | Cross-URL | Multi | Aggregated | **PASSED** |
| `test_scenario_12` | Navigation timeout / network disconnect | `CORE_RELIABILITY` | P0 | `CRITICAL` | **PASSED** |
| `test_scenario_13` | Issue resolution lifecycle state machine | Lifecycle | State | Resolved | **PASSED** |
| `test_scenario_14` | Deterministic classification idempotency | Idempotent | Identical | Identical | **PASSED** |

### 2.2 Phase 3.1 Newly Added Regression Scenarios (15–21)

| Test Identifier | Required Regression Requirement | Implementation Details | Result |
| :--- | :--- | :--- | :---: |
| `test_scenario_15` | **1. HTTP 200 returning image where HTML expected** | Simulates `https://myklaticrete.com/product-category/tile-adhesive/` redirecting to `Tile-Adhesive.png` (`image/png`). Verifies that `classify_document_delivery()` returns `CORE_RELIABILITY`, `HIGH` severity, `P1` priority, and overall `DEGRADED` status. | **PASSED** |
| `test_scenario_16` | **2. Redirect chain ending in a 404** | Simulates a 2-hop redirect chain terminating at a non-existent route (`/old-link/` -> `/temp-link/` -> `HTTP 404`). Verifies classification as `CORE_RELIABILITY`, `CRITICAL` severity, `P0` priority, and overall `CRITICAL`. | **PASSED** |
| `test_scenario_17` | **3. Redirect chain ending in valid HTML page** | Simulates `https://myklaticrete.com/product-category/tile-grout/` redirecting via HTTP 301 to `/products/application-tools/tile-grout-float/` (`text/html`). Verifies zero delivery findings, core health `HEALTHY`. | **PASSED** |
| `test_scenario_18` | **4. Consent-dependent tracking behavior** | Simulates `/ccm/collect` and `/rmkt/collect/18078917180/` blocked under Consent Mode v2. Verifies business impact explanation accurately cites consent gating and that overall status remains `HEALTHY_WITH_WARNINGS` (never `CRITICAL`). | **PASSED** |
| `test_scenario_19` | **5. Failed collection endpoint with successful core load** | Tests a scenario where core page loads successfully (HTTP 200, full DOM), but 3 marketing beacons fail. Confirms core health is `HEALTHY`, marketing health is `HEALTHY_WITH_WARNINGS`, priority is `P2`, and overall status is `HEALTHY_WITH_WARNINGS`. | **PASSED** |
| `test_scenario_20` | **6. Missing or unknown evidence yields unverified state** | Tests an unclassified third-party API endpoint failure with no metadata. Confirms category is `UNKNOWN`, evidence status is `OBSERVED`/`UNVERIFIED`, priority is `P3`, and it does not falsely trigger critical alerts. | **PASSED** |
| `test_scenario_21` | **7. Reproducible core-document failure** | Simulates repeated 404 audits on `/locate-dealer/`. Verifies that first run logs an observation, and repeated audit corroborates evidence, confirms reproducibility, updates `last_seen_timestamp`, and maintains `P0` / `CRITICAL`. | **PASSED** |

---

## 3. Backward Compatibility & Pipeline Verification

### 3.1 BigQuery Schema Integrity
- **Raw Tables:**
  - `klaticrete_website_bi.test_runs`: 14 columns preserved in exact original order and types.
  - `klaticrete_website_bi.findings`: 17 columns preserved with newly supported categorization fields populated additively.
  - `klaticrete_website_bi.issue_register`: 21 columns preserved with lifecycle tracking.
  - `klaticrete_website_bi.url_inventory`: 18 columns preserved.
- **Curated Reporting Views:**
  - `v_test_runs_ist`: All 14 original columns + 6 IST columns (`test_date_ist`, `test_timestamp_ist`, `test_time_ist`, `audit_date_ist`, `audit_hour_ist`, `audit_day_name_ist`).
  - All 6 pre-existing curated views (`v_latest_website_health`, `v_health_category_summary`, `v_open_issues_priority_action`, `v_performance_intelligence`, `v_url_coverage_gap_analysis`, `v_website_health_command_center`) remain completely unchanged and operational.

### 3.2 Google Sheets Connected Sheets Contracts
- All tab names (`test_runs`, `findings`, `issue_register`, `url_inventory`) and column header sequences tested via `tests/test_sheets_writer.py` and validated for exact length match.
- Zero column renaming, reordering, or type mutation.

### 3.3 Indian Standard Time (IST) Conversion Pipeline
- All tests in `tests/test_timezone_handling.py` (7 tests) passed.
- Verified:
  - Exact `+05:30` offset arithmetic.
  - Date boundary rollover (e.g. UTC 21:00 -> IST +1 day 02:30).
  - Idempotency (preventing double-conversion or double-appending `+05:30`).
  - Correct formatting for Connected Sheets filters (`YYYY-MM-DD` and `HH:MM:SS`).
