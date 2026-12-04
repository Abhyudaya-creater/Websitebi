# Phase 4 — Production Rollback Playbook for Website Health Classifier

**Document Reference:** `reports/health_classifier_rollback.md`  
**Author:** Antigravity BI Reliability & Cloud Operations  
**Date:** 2026-10-16  
**GCP Project:** `martech-end-to-end-bi-project`  
**Dataset:** `klaticrete_website_bi`  
**Target Cloud Run Job:** `klaticrete-diagnostic-job` (region: `us-central1`)  
**Status:** ACTIVE EMERGENCY PLAYBOOK

---

## 1. Rollback Overview & Triggers

This emergency playbook provides an immediate, zero-risk procedure to restore the production Website BI diagnostic system to its known stable baseline if any anomaly is observed post-deployment.

### When to Trigger Rollback
Execute this rollback procedure immediately if any of the following occur:
1. The Cloud Run verification job fails with a non-zero exit status or error `EXECUTION_FAILED`.
2. The job times out (> 180 seconds).
3. The Playwright container fails to navigate or crashes due to container environment issues.
4. Ingestion into BigQuery throws schema mismatch exceptions.
5. Curated views or Google Sheets Connected Sheets report column or type discrepancies.
6. IST timezone values deviate from the strict UTC+05:30 contract.

---

## 2. Baseline Production Image Reference

The prior stable production image has been preserved in Artifact Registry with an immutable digest:

* **Repository:** `us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner`
* **Baseline Tag:** `v1`
* **Immutable Digest:** `sha256:169297ba5219411a120441debc5269e5ca295650a2f6cae0139cdd5e8e383f40`
* **Full Image URI:**
  ```
  us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner:v1@sha256:169297ba5219411a120441debc5269e5ca295650a2f6cae0139cdd5e8e383f40
  ```

---

## 3. Instant Rollback Execution

### Step 3.1 — Revert Cloud Run Job Image Pointer
Execute the following single gcloud command to immediately point the Cloud Run Job back to the `:v1` image:

```bash
gcloud run jobs update klaticrete-diagnostic-job \
  --image=us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner:v1 \
  --region=us-central1 \
  --project=martech-end-to-end-bi-project
```

* **Execution Time:** ~5 to 10 seconds.
* **Operational Impact:** Immediate. Cloud Run Jobs do not maintain persistent instances; subsequent scheduled executions will immediately pull and run the stable `:v1` container.

---

### Step 3.2 — Verify Job Configuration Restoration
Confirm that the Cloud Run Job metadata reflects the restored `:v1` container image:

```bash
gcloud run jobs describe klaticrete-diagnostic-job \
  --region=us-central1 \
  --project=martech-end-to-end-bi-project \
  --format="value(spec.template.spec.template.spec.containers[0].image)"
```
* **Expected Output:** `us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner:v1`

---

### Step 3.3 — Confirm Scheduler Alignment
Confirm that the Cloud Scheduler job remains active and targeted at the Cloud Run Job:

```bash
gcloud scheduler jobs describe klaticrete-bi-scheduled-audit \
  --location=us-central1 \
  --project=martech-end-to-end-bi-project \
  --format="value(state,schedule)"
```
* **Expected Output:** `ENABLED | 0 */6 * * *`

---

## 4. BigQuery Data Remediation (If Corrupted Run Ingested)

If the aborted run wrote invalid or partial rows to BigQuery, execute the following isolated cleanup query (replacing `'FAILED_RUN_ID'` with the actual `test_run_id`):

```sql
-- 1. Remove orphaned findings
DELETE FROM `martech-end-to-end-bi-project.klaticrete_website_bi.findings`
WHERE test_run_id = 'FAILED_RUN_ID';

-- 2. Remove invalid test run header
DELETE FROM `martech-end-to-end-bi-project.klaticrete_website_bi.test_runs`
WHERE test_run_id = 'FAILED_RUN_ID';
```

---

## 5. Rollback Verification Sign-Off

Upon executing Steps 3.1–3.3:
1. The Cloud Run Job is restored to `v1`.
2. The scheduled 6-hour audit cadence continues without interruption.
3. BigQuery curated views and Connected Sheets reports remain operational.
