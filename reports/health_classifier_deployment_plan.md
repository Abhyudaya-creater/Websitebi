# Phase 4 — Controlled Production Deployment Plan for Website Health Classifier

**Document Reference:** `reports/health_classifier_deployment_plan.md`  
**Author:** Antigravity BI Reliability & Cloud Operations  
**Date:** 2026-10-16  
**GCP Project:** `martech-end-to-end-bi-project`  
**Dataset:** `klaticrete_website_bi`  
**Target Cloud Run Job:** `klaticrete-diagnostic-job` (region: `us-central1`)  
**Target Cloud Scheduler:** `klaticrete-bi-scheduled-audit` (region: `us-central1`)  
**Deployment Status:** DEPLOYED & FULLY VERIFIED IN PRODUCTION

---

## 1. Overview & Deployment Objectives

The Phase 4 deployment releases the enhanced, evidence-based website health classification engine developed and verified in Phase 3.1 to production.

The Phase 3.1 release resolves the critical classification gaps discovered during the 5-URL evaluation:
1. **Document Delivery Classification:** Distinguishes HTTP 200 transport success from genuine HTML page delivery, preventing misdirected media files (`Tile-Adhesive.png`) from falsely reporting as `HEALTHY`.
2. **Deterministic Broken Route Handling:** Classifies reproducible main-document 404s (`/locate-dealer/`) as `CORE_RELIABILITY`, Severity `CRITICAL`, Business Priority `P0`.
3. **Marketing Measurement Gating:** Accurately isolates non-fatal telemetry aborts (`/ccm/collect`, `/rmkt/collect/...`) as `MARKETING_MEASUREMENT` warnings without unwarranted site-wide `CRITICAL` escalations or uncorroborated conversion loss claims.
4. **Preservation of IST Pipeline & Contracts:** Fully preserves Indian Standard Time (`Asia/Kolkata`) views, BigQuery schemas, and Google Sheets Connected Sheets contracts.

---

## 2. Pre-Deployment Verification Summary

| Verification Item | Requirement | Verification Command / Evidence | Status |
| :--- | :--- | :--- | :---: |
| **Unit & Regression Suite** | 100% pass across all 53 tests | `pytest -v` $\rightarrow$ 53 passed in 16.24s | **VERIFIED** |
| **Working Tree Cleanliness** | No unintended or unreviewed file mutations | `git status` inspected; only clean Phase 3.1 files present | **VERIFIED** |
| **Container Build Context** | `Dockerfile` copies `src/` and `schemas/` cleanly | `.dockerignore` preserves `src/health_classifier.py` and application modules | **VERIFIED** |
| **BigQuery Table Schemas** | 4 raw tables intact in types, column order, and count | Python BigQuery API check: `findings` (15 col), `issue_register` (12 col), `test_runs` (14 col), `url_inventory` (7 col) | **VERIFIED** |
| **BigQuery Curated Views** | 7 views operational without modifications | `v_test_runs_ist`, `v_website_health_command_center`, `v_latest_website_health`, etc. active | **VERIFIED** |
| **Current Cloud Run Config** | Exact container image, resources, and service account captured | `gcloud run jobs describe klaticrete-diagnostic-job --region=us-central1` captured | **VERIFIED** |
| **Current Schedule Config** | Scheduler cadence and target URI captured | `gcloud scheduler jobs describe klaticrete-bi-scheduled-audit` captured | **VERIFIED** |

---

## 3. Production Infrastructure Specifications

### 3.1 Cloud Run Job Specification
* **Name:** `klaticrete-diagnostic-job`
* **Region:** `us-central1`
* **Namespace (Project Number):** `<GCP_PROJECT_NUMBER>`
* **Service Account:** `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com`
* **Deployed Image:** `us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner:v2-classifier-phase31`
* **Deployed Digest:** `sha256:baaea1d75faafea7e0dbb059cf0eba693bb0aa2121752010654e8016dc87b39f`
* **CPU / Memory:** 1 vCPU / 2 GiB
* **Timeout:** 180 seconds
* **Max Retries:** 1
* **Execution Environment:** `gen2`

### 3.2 Cloud Scheduler Job Specification
* **Name:** `projects/martech-end-to-end-bi-project/locations/us-central1/jobs/klaticrete-bi-scheduled-audit`
* **Schedule:** `0 */6 * * *` (Every 6 hours)
* **Timezone:** `Etc/UTC`
* **State:** `ENABLED`
* **Target URI:** `https://us-central1-run.googleapis.com/v2/projects/martech-end-to-end-bi-project/locations/us-central1/jobs/klaticrete-diagnostic-job:run`
* **Target Service Account:** `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com`
* **Status:** Unaltered and fully active.

---

## 4. Execution Record & Ingestion Verification

* **Cloud Build ID:** `3669ea47-60a0-4043-bbec-25ea70e780f4` (Duration: 1m16s, Status: SUCCESS)
* **Cloud Run Update:** Job updated to `:v2-classifier-phase31`
* **Verification Execution Name:** `klaticrete-diagnostic-job-dqhzl`
* **Execution Completion Status:** `EXECUTION_SUCCEEDED` (Exit Code 0)
* **Generated Test Run ID:** `diag_live_pw_20261016_060701`
* **BigQuery Verification:**
  - `test_runs` written: 1 row (Total: 20 rows)
  - `findings` written: 1 row (Total: 39 rows)
  - `issue_register` updated: 0 duplicates, existing issue key updated (Total: 11 active issues)
  - `v_test_runs_ist` verified: `test_datetime_ist = 2026-10-16 11:37:01`, `reporting_timezone = Asia/Kolkata`
  - `v_website_health_command_center` verified: Freshness `47 min ago`, Health `Healthy`, `is_latest_run = True`

---

## 5. Deployment Final Sign-Off

$$\mathbf{DEPLOYMENT\ STATUS:\ COMPLETE\ \&\ OPERATIONAL}$$

All pre-deployment checks, image builds, Cloud Run updates, execution tests, and BigQuery read-back validations have completed successfully with zero regressions.
