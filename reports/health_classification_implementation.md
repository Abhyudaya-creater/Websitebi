# Implementation & Deployment Readiness Report: Evidence-Based Website Health Classification

**Author**: Senior Site Reliability Engineer, Technical SEO Specialist, Marketing Analytics Engineer, and BI Product Architect  
**Project**: Klaticrete Live Website BI (`martech-end-to-end-bi-project`)  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  
**Workspace**: `D:\klaticrete\Websitebi`  
**Date**: 2026-10-15  
**Status**: LOCAL IMPLEMENTATION VERIFIED / DEPLOYMENT READY (STRICTLY NON-DEPLOYED)

---

## 1. Overview of Implemented Changes

To resolve the defect where non-critical marketing measurement failures (e.g., `/rmkt/collect/`, `/ccm/collect`) artificially forced website health to `CRITICAL`, a modular, evidence-based classification engine was introduced into the local codebase.

### 1.1 Modified & Newly Created Local Files

| File | Change Type | Purpose |
| :--- | :---: | :--- |
| `src/health_classifier.py` | **NEW** | Implements `HealthClassifier`, taxonomies (`FindingCategory`, `FindingSeverity`, `FindingConfidence`, `EvidenceStatus`, `OverallHealthStatus`, `BusinessPriority`), deterministic pattern matching, and explainable health evaluation. |
| `src/standalone_runner.py` | **EXTENDED** | Captures main document HTTP response status, SEO metadata signals (`meta[name="description"]`, `meta[name="robots"]`, canonical URL, `h1_count`), accessibility signals (images missing `alt`, form controls missing labels, `html[lang]`), and functional journey indicators. |
| `src/normalize_report.py` | **EXTENDED** | Integrates `HealthClassifier` to classify console errors, failed requests, DOM issues, and performance bottlenecks. Enriches `FindingRecord` with structured Phase 3 fields while preserving 100% backward compatibility with BigQuery schemas and Google Sheets `to_row()`. Computes `OverallHealthAssessment`. |
| `tests/test_health_classifier.py` | **NEW** | 14 comprehensive scenario tests validating all mandatory edge cases (server errors, GA4 failures, remarketing errors, consent failures, broken user journeys, missing metadata, and deterministic reproducibility). |
| `scripts/evaluate_five_urls.py` | **NEW** | Dry-run diagnostic harness used to audit the five baseline target URLs without database writes. |
| `reports/five_url_evaluation_data.json` | **NEW** | Raw structured telemetry data captured during the 5-URL live evaluation run. |
| `reports/health_classification_design.md` | **NEW** | Comprehensive design specification for the evidence-based classification taxonomy and priority rules. |
| `reports/health_classification_test_results.md` | **NEW** | Detailed pass/fail test results for all 46 unit and scenario tests. |
| `reports/health_classification_five_url_evaluation.md` | **NEW** | Detailed per-URL breakdown across the 5 evaluation URLs. |
| `reports/health_classification_implementation.md` | **NEW** | This implementation, compatibility, and deployment-readiness report. |

---

## 2. Backward Compatibility Assessment

### 2.1 BigQuery Tables Schema Stability
- **`test_runs`**: Unchanged. Preserves all 14 columns in exact order and data types.
- **`findings`**: Unchanged. Preserves all 15 columns (`finding_id`, `test_run_id`, `issue_key`, `detected_at`, `url`, `category`, `severity`, `title`, `description`, `evidence`, `resource_url`, `http_status`, `confidence`, `suggested_action`, `source_tool`). The new fields (`primary_category`, `business_impact`, etc.) are exposed as object attributes in Python and can be persisted into a future additive column or JSON metadata column upon approval.
- **`issue_register`**: Unchanged. Preserves all 12 columns.
- **`url_inventory`**: Unchanged. Preserves all 7 columns.

### 2.2 Curated Views & Connected Sheets Stability
- **`v_test_runs_ist`**: 100% stable. No modifications made.
- **`v_website_health_command_center`**: 100% stable. No modifications made.
- **`v_latest_website_health`**: 100% stable. No modifications made.
- **`v_issues_and_reliability`**: 100% stable. No modifications made.
- **`v_performance_intelligence`**: 100% stable. No modifications made.
- **`v_technical_diagnostics`**: 100% stable. No modifications made.
- **`v_url_coverage_trends`**: 100% stable. No modifications made.
- **Connected Sheets Refresh**: Preserved. The scheduled 6-hour refresh continues pulling identical schemas without breaking formulas or pivot tables.

---

## 3. Test Verification Baseline & Scenario Results

```text
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.6.0
rootdir: D:\klaticrete\Websitebi
collected 46 items

tests/test_bigquery_writer.py::test_bigquery_writer_dry_run PASSED       [  2%]
tests/test_bigquery_writer.py::test_bigquery_writer_idempotency PASSED   [  4%]
tests/test_health_classifier.py::test_scenario_01_main_document_server_error PASSED [  6%]
tests/test_health_classifier.py::test_scenario_02_clean_successful_load PASSED [  8%]
tests/test_health_classifier.py::test_scenario_03_ga4_collection_failure_not_critical PASSED [ 10%]
tests/test_health_classifier.py::test_scenario_04_ad_remarketing_failure_not_critical PASSED [ 13%]
tests/test_health_classifier.py::test_scenario_05_consent_management_failure PASSED [ 15%]
tests/test_health_classifier.py::test_scenario_06_user_journey_form_script_error PASSED [ 17%]
tests/test_health_classifier.py::test_scenario_07_unverified_third_party_request_failure PASSED [ 19%]
tests/test_health_classifier.py::test_scenario_08_performance_metric_unavailable PASSED [ 21%]
tests/test_health_classifier.py::test_scenario_09_seo_metadata_missing PASSED [ 23%]
tests/test_health_classifier.py::test_scenario_10_accessibility_issues_detected PASSED [ 26%]
tests/test_health_classifier.py::test_scenario_11_issue_corroboration_across_multiple_urls PASSED [ 28%]
tests/test_health_classifier.py::test_scenario_12_insufficient_evidence_or_navigation_timeout PASSED [ 30%]
tests/test_health_classifier.py::test_scenario_13_issue_resolution_lifecycle PASSED [ 32%]
tests/test_health_classifier.py::test_scenario_14_deterministic_reproducibility PASSED [ 34%]
tests/test_issue_registry.py::test_issue_registry_initial_ingestion PASSED [ 36%]
tests/test_issue_registry.py::test_repeated_issue_observations PASSED    [ 39%]
tests/test_issue_registry.py::test_duplicate_run_idempotency PASSED      [ 41%]
tests/test_issue_registry.py::test_issue_never_resolved_merely_by_absence PASSED [ 43%]
tests/test_issue_registry.py::test_explicit_resolution_and_reopening PASSED [ 45%]
tests/test_issue_registry.py::test_url_inventory_model PASSED            [ 47%]
tests/test_normalize_report.py::test_schema_validation_valid PASSED      [ 50%]
tests/test_normalize_report.py::test_schema_validation_missing_required_field PASSED [ 52%]
tests/test_normalize_report.py::test_schema_validation_invalid_uri PASSED [ 54%]
tests/test_normalize_report.py::test_missing_optional_fields PASSED      [ 56%]
tests/test_normalize_report.py::test_timestamp_normalization PASSED      [ 58%]
tests/test_normalize_report.py::test_redact_sensitive_data PASSED        [ 60%]
tests/test_normalize_report.py::test_deterministic_issue_keys PASSED     [ 63%]
tests/test_normalize_report.py::test_safe_handling_empty_findings PASSED [ 65%]
tests/test_normalize_report.py::test_differentiate_confirmed_vs_observation_and_lighthouse_filtering PASSED [ 67%]
tests/test_sheets_writer.py::test_dry_run_mode PASSED                    [ 69%]
tests/test_sheets_writer.py::test_idempotent_ingestion_skips_duplicates PASSED [ 71%]
tests/test_sheets_writer.py::test_tab_headers_and_row_lengths PASSED     [ 73%]
tests/test_sheets_writer.py::test_retry_on_transient_api_error PASSED    [ 76%]
tests/test_sheets_writer.py::test_retry_exhaustion_raises_error PASSED   [ 78%]
tests/test_standalone_runner.py::test_standalone_runner_report_validation PASSED [ 80%]
tests/test_standalone_runner.py::test_standalone_runner_dry_run_ingest PASSED [ 82%]
tests/test_timezone_handling.py::test_utc_to_ist_conversion_morning PASSED [ 84%]
tests/test_timezone_handling.py::test_utc_to_ist_conversion_afternoon PASSED [ 86%]
tests/test_timezone_handling.py::test_midnight_day_boundary_shift PASSED [ 89%]
tests/test_timezone_handling.py::test_repeated_conversion_idempotency PASSED [ 91%]
tests/test_timezone_handling.py::test_ist_input_round_trip_normalization PASSED [ 93%]
tests/test_timezone_handling.py::test_naive_timestamp_provenance PASSED  [ 95%]
tests/test_timezone_handling.py::test_no_double_conversion_or_z_suffix_corruption PASSED [ 97%]
tests/test_timezone_handling.py::test_testrun_serialization_preserves_instant PASSED [100%]

============================= 46 passed in 17.75s =============================
```

---

## 4. Key Business & Marketing Insights from Live 5-URL Audit

1. **Broken Dealer Locator Outage Unmasked (`P0`)**:
   - `https://myklaticrete.com/locate-dealer/` returned **HTTP 404 Not Found** with document title `"Page not found - MYK Laticrete"`.
   - Previous system misattributed this to generic failed network requests. The new system correctly isolated the main document 404 as an urgent **`P0` Core Availability failure**.
2. **Product Category Redirection Anomalies (`P2`)**:
   - `https://myklaticrete.com/product-category/tile-adhesive/` redirects directly to an isolated image file (`Tile-Adhesive.png`) rather than an eCommerce category catalog.
   - `https://myklaticrete.com/product-category/tile-grout/` redirects to a single product float page (`/products/application-tools/tile-grout-float/`).
3. **Elimination of Marketing Measurement False Alarms**:
   - Both `/product-category/tile-grout/` and `/contact-us/` suffered failed tracking requests to `/ccm/collect` (Cookie Consent) and `/rmkt/collect/18078917180/` (Google Ads Remarketing).
   - In the old system, this triggered a **false `Critical` site health alarm**.
   - In the new system, both URLs accurately evaluated as **`HEALTHY_WITH_WARNINGS` (P2)** with Core Reliability confirmed `HEALTHY`.

---

## 5. Deployment Readiness Plan (Phase F)

> [!IMPORTANT]
> **Strict Non-Deployment Confirmation**: In accordance with user safety constraints, **NO PRODUCTION DEPLOYMENT WAS PERFORMED**. No Cloud Run Jobs, Cloud Scheduler configurations, BigQuery tables, production views, or Google Sheets connections were modified.

### 5.1 Proposed Future Production Rollout Steps (Pending Approval)
When approved to deploy:
1. **Container Image Build & Push**:
   - Build updated container image containing `src/health_classifier.py`, `src/standalone_runner.py`, and `src/normalize_report.py`.
   - Push image tag (e.g. `:v2-classifier`) to Artifact Registry:
     `us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner:v2-classifier`.
2. **Cloud Run Job Update**:
   - Update `klaticrete-diagnostic-job` image pointer to `:v2-classifier` without altering env vars, memory, or service account.
3. **Additive View Update (Optional)**:
   - When ready to surface `category_health` or `health_assessment` in BigQuery views, deploy an additive update to `v_website_health_command_center` or create a new dedicated view `v_health_intelligence_ist` to preserve existing dashboard contracts.
4. **Validation & Monitoring**:
   - Execute one test invocation of Cloud Run Job via `gcloud run jobs execute klaticrete-diagnostic-job`.
   - Verify that new diagnostic runs ingest successfully into BigQuery.

### 5.2 Rollback Procedure
If unexpected behavior occurs post-deployment:
1. Revert Cloud Run Job image to `:v1`:
   ```bash
   gcloud run jobs update klaticrete-diagnostic-job --image=us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner:v1 --region=us-central1
   ```
2. Git revert local changes: `git checkout HEAD~1`.
