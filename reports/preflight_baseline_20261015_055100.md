# Preflight and Baseline Report: Security Hardening & Least Privilege
**Timestamp**: 2026-10-15T05:51:00Z (2026-10-15 11:21:00 IST)  
**Project**: `martech-end-to-end-bi-project`  
**Billing Account**: `<BILLING_ACCOUNT_ID>`  
**Environment**: Production Hardening — Klaticrete Website BI

---

## 1. Verified Target Environment

| Attribute | Verified Value | Status |
| :--- | :--- | :---: |
| **Active gcloud Account** | `<ADMIN_EMAIL>` | Verified |
| **GCP Project ID** | `martech-end-to-end-bi-project` | Verified |
| **Linked Billing Account** | `billingAccounts/<BILLING_ACCOUNT_ID>` (`billingEnabled: true`) | Verified |
| **Runtime Service Account** | `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com` | Verified |
| **Cloud Run Job** | `klaticrete-diagnostic-job` (region: `us-central1`) | Verified |
| **Cloud Scheduler Job** | `klaticrete-bi-scheduled-audit` (cadence: `0 */6 * * *`) | Verified |
| **Target BigQuery Dataset** | `martech-end-to-end-bi-project.klaticrete_website_bi` | Verified |
| **Container Image** | `us-central1-docker.pkg.dev/martech-end-to-end-bi-project/klaticrete-containers/diagnostic-runner:v1` | Verified |

---

## 2. Baseline IAM Policies (Before-State)

### A. Project-Level IAM Policy (`martech-end-to-end-bi-project`)
For runtime service account `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com`:
- `roles/bigquery.dataEditor` — **Broad Project-Level** (grants data editing across all current/future datasets)
- `roles/bigquery.jobUser` — **Project-Level** (required for creating BigQuery query and batch load jobs)
- `roles/logging.logWriter` — **Project-Level** (required for writing Cloud Run container execution logs)
- `roles/run.invoker` — **Broad Project-Level** (grants invoke permissions on all current/future Cloud Run services/jobs)

### B. BigQuery Dataset Access Entries (`klaticrete_website_bi`)
- `specialGroup: projectWriters` -> `roles/bigquery.dataEditor` (inherited)
- `specialGroup: projectOwners` -> `roles/bigquery.admin`
- `specialGroup: projectReaders` -> `roles/bigquery.dataViewer`
- `userByEmail: <ADMIN_EMAIL>` -> `roles/bigquery.admin`
- *Explicit `klaticrete-runner` grant*: **None** (currently relies entirely on broad project-level `projectWriters`).

### C. Cloud Run Job IAM Policy (`klaticrete-diagnostic-job`)
- Policy: Empty (`{"etag": "ACAB"}`).
- *Explicit `klaticrete-runner` grant*: **None** (currently relies entirely on broad project-level `roles/run.invoker`).

### D. Cloud Scheduler Job Configuration (`klaticrete-bi-scheduled-audit`)
- Target URI: `https://us-central1-run.googleapis.com/v2/projects/martech-end-to-end-bi-project/locations/us-central1/jobs/klaticrete-diagnostic-job:run`
- HTTP Method: `POST`
- OAuth Service Account: `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com`
- State: `ENABLED`
- Schedule: `0 */6 * * *` (UTC)
- Next Scheduled Execution: `2026-10-15T06:00:00Z`

---

## 3. Cloud Billing Budget Preflight Status
- **Target Budget**: $5.00 USD/month, scoped to `martech-end-to-end-bi-project`, alert thresholds at 50% ($2.50), 80% ($4.00), 100% ($5.00), recipient: `<ADMIN_EMAIL>`.
- **Preflight Check**: Executing `gcloud billing budgets list --billing-account=<BILLING_ACCOUNT_ID>` and calling `https://billingbudgets.googleapis.com/v1/billingAccounts/<BILLING_ACCOUNT_ID>/budgets` revealed:
  `API [billingbudgets.googleapis.com] not enabled on project [martech-end-to-end-bi-project]. (403 PERMISSION_DENIED: SERVICE_DISABLED)`.
- **Governing Rule**: Per Non-negotiable Execution Rules: *"Do not enable additional services... without approval."*
- **Action Required**: Seek approval to enable `billingbudgets.googleapis.com` or verify via Console.

---

## 4. Planned Least-Privilege Narrowing Path

1. **Step 1 (Add Narrow BigQuery Grant)**:
   Grant `roles/bigquery.dataEditor` to `klaticrete-runner` explicitly on dataset `klaticrete_website_bi`.
2. **Step 2 (Regression Test 1)**:
   Execute controlled run of `klaticrete-diagnostic-job` to prove BigQuery ingestion, schema validation, and logging work with the dataset-level grant in place.
3. **Step 3 (Remove Broad Project BigQuery Grant)**:
   Remove project-level `roles/bigquery.dataEditor` binding for `klaticrete-runner`.
4. **Step 4 (Regression Test 2)**:
   Execute controlled run of `klaticrete-diagnostic-job` to prove pipeline remains fully operational without project-wide BigQuery access.
5. **Step 5 (Add Narrow Cloud Run Invoker Grant)**:
   Grant `roles/run.invoker` to `klaticrete-runner` explicitly on Cloud Run Job `klaticrete-diagnostic-job`.
6. **Step 6 (Regression Test 3)**:
   Verify job execution using resource-level invoker grant.
7. **Step 7 (Remove Broad Project Invoker Grant)**:
   Remove project-level `roles/run.invoker` binding for `klaticrete-runner`.
8. **Step 8 (Final Regression Test 4)**:
   Confirm complete end-to-end pipeline functionality under the hardened least-privilege configuration.
