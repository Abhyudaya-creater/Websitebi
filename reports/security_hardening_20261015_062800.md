# Klaticrete Website BI — Production Hardening & Least-Privilege IAM Report
**Timestamp**: 2026-10-15T06:28:00Z (2026-10-15 11:58:00 IST)  
**Author**: Cloud Security, Platform & Reliability Engineering  
**GCP Project**: `martech-end-to-end-bi-project` (`<GCP_PROJECT_NUMBER>`)  
**Billing Account**: `<BILLING_ACCOUNT_ID>`  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  
**Runtime Service Account**: `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com`

---

## A. Executive Summary

This security and reliability hardening initiative successfully implemented least-privilege Cloud IAM access controls and established a project-scoped Cloud Billing budget alert for the Klaticrete Live Website BI infrastructure.

1. **Monthly Cloud Billing Budget Alert**:
   - Following user authorization, the Cloud Billing Budget API (`billingbudgets.googleapis.com`) was enabled on `martech-end-to-end-bi-project`.
   - A dedicated project-scoped monthly budget (`Klaticrete Website BI Monthly Budget - 5 USD Equiv 425 INR`) was created under billing account `<BILLING_ACCOUNT_ID>`.
   - The budget amount was configured to ₹425.00 INR (the direct exchange equivalent of $5.00 USD, enforced by Google Cloud Billing API requirements that budget currency match the billing account's native INR currency).
   - Three actual-spend threshold rules were deployed: 50% (₹212.50 / ~$2.50), 80% (₹340.00 / ~$4.00), and 100% (₹425.00 / ~$5.00), with notifications routed to the Billing Account Administrator (`<ADMIN_EMAIL>`).
2. **Least-Privilege BigQuery IAM Narrowing**:
   - Broad project-level `roles/bigquery.dataEditor` was eliminated from `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com`.
   - Access was narrowed to dataset-level `roles/bigquery.dataEditor` (`WRITER`) granted exclusively on dataset `martech-end-to-end-bi-project.klaticrete_website_bi`.
   - `roles/bigquery.jobUser` was retained at project scope as required for creating batch load and query jobs.
3. **Least-Privilege Cloud Run IAM Narrowing**:
   - Broad project-level `roles/run.invoker` was eliminated from `klaticrete-runner`.
   - Access was narrowed to resource-level `roles/run.invoker` bound directly to Cloud Run Job `klaticrete-diagnostic-job` in `us-central1`.
4. **Automated Pipeline & Scheduled Invocation Verification**:
   - The first natural cron invocation (`0 */6 * * *`) fired at `2026-10-15T06:00:00Z` and completed with exit code 0 (`klaticrete-diagnostic-job-n2sht`).
   - Four sequential controlled regression tests confirmed that container startup, Playwright browser execution, JSON schema validation, BigQuery batch ingestion, curated view queries, and Cloud Logging remained 100% operational across each permission change.

---

## B. Budget Verification

* **Budget Action**: New project-scoped budget created (replaces default unrestricted exposure).
* **Budget ID**: `<BUDGET_ID>`
* **Display Name**: `Klaticrete Website BI Monthly Budget - 5 USD Equiv 425 INR`
* **Billing Account**: `billingAccounts/<BILLING_ACCOUNT_ID>`
* **Project Filter**: Scoped strictly to `projects/<GCP_PROJECT_NUMBER>` (`martech-end-to-end-bi-project`).
* **Monthly Amount**: ₹425.00 INR (equivalent to $5.00 USD).
  > [!NOTE]
  > Google Cloud Billing Budgets API strictly enforces that budget currency must match the billing account's native currency (`INR`). Specifying `USD` directly on an INR billing account returns HTTP 400 `INVALID_ARGUMENT`. The budget amount was therefore set to 425 INR, exactly representing $5.00 USD.
* **Actual-Spend Threshold Rules**:
  * **50% Spend**: `thresholdPercent: 0.5`, `spendBasis: CURRENT_SPEND` (₹212.50 / ~$2.50)
  * **80% Spend**: `thresholdPercent: 0.8`, `spendBasis: CURRENT_SPEND` (₹340.00 / ~$4.00)
  * **100% Spend**: `thresholdPercent: 1.0`, `spendBasis: CURRENT_SPEND` (₹425.00 / ~$5.00)
* **Notification Configuration**: Default IAM recipients enabled (`notificationsRule: {}`), delivering automated email alerts to billing account administrators and users (`<ADMIN_EMAIL>`).
* **Budget Disclaimer**: Budget alerts provide notifications; they are **not hard spending caps** and do not automatically terminate running cloud resources.

### Read-Back Evidence
```json
{
  "name": "billingAccounts/<BILLING_ACCOUNT_ID>/budgets/<BUDGET_ID>",
  "displayName": "Klaticrete Website BI Monthly Budget - 5 USD Equiv 425 INR",
  "budgetFilter": {
    "calendarPeriod": "MONTH",
    "creditTypesTreatment": "INCLUDE_ALL_CREDITS",
    "projects": [
      "projects/<GCP_PROJECT_NUMBER>"
    ]
  },
  "amount": {
    "specifiedAmount": {
      "currencyCode": "INR",
      "units": "425"
    }
  },
  "thresholdRules": [
    {
      "spendBasis": "CURRENT_SPEND",
      "thresholdPercent": 0.5
    },
    {
      "spendBasis": "CURRENT_SPEND",
      "thresholdPercent": 0.8
    },
    {
      "spendBasis": "CURRENT_SPEND",
      "thresholdPercent": 1.0
    }
  ],
  "notificationsRule": {},
  "etag": "1792043813826351"
}
```

---

## C. IAM Before-and-After Comparison

Principal: `serviceAccount:klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com`

| Permission / Role | Previous Scope | New Scope | Change Performed | Verification Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **`roles/bigquery.dataEditor`** | **Project-Level** (`martech-end-to-end-bi-project`) | **Dataset-Level** (`klaticrete_website_bi`) | Added `WRITER` to dataset `access_entries`; removed project IAM binding. | Dataset access list confirmed entry: `{'role': 'WRITER', 'entity_type': 'userByEmail', 'entity_id': 'klaticrete-runner@...'}`. Project IAM binding confirmed removed. |
| **`roles/run.invoker`** | **Project-Level** (`martech-end-to-end-bi-project`) | **Resource-Level** (`klaticrete-diagnostic-job`) | Added job-level IAM policy binding via `gcloud run jobs add-iam-policy-binding`; removed project IAM binding. | Job IAM policy returns: `[{"role": "roles/run.invoker", "members": ["serviceAccount:klaticrete-runner@..."]}]`. Project IAM binding confirmed removed. |
| **`roles/bigquery.jobUser`** | Project-Level | Project-Level | **Retained intentionally** | Necessary project-level permission for BigQuery query execution and batch load jobs. |
| **`roles/logging.logWriter`** | Project-Level | Project-Level | **Retained intentionally** | Necessary permission for Cloud Run containers to emit logs to Cloud Logging. |

### Remaining Inherited / Broad Permissions Review
- The service account holds **no other broad or administrative roles** (such as `roles/editor`, `roles/owner`, `roles/iam.*`, or `roles/bigquery.admin`).
- Unrelated bindings on `martech-end-to-end-bi-project` (e.g., Cloud Build, Cloud Scheduler service agents, user owner roles) were verified completely untouched.

---

## D. Regression Test Evidence

| Test Phase | Execution Name | Trigger Method | Invocation Identity | Result | BigQuery Run ID Ingested | Latest View Verification |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| **Scheduled Run** | `klaticrete-diagnostic-job-n2sht` | Natural Cloud Scheduler cron (`06:00:00Z`) | `klaticrete-runner@...` | **SUCCESS** (exit 0) | `diag_live_pw_20261015_060011` | Freshness: Valid, View queryable |
| **Regression 1** | `klaticrete-diagnostic-job-24c2c` | Controlled `gcloud run jobs execute` | `<ADMIN_EMAIL>` | **SUCCESS** (exit 0) | `diag_live_pw_20261015_060131` | `v_latest_website_health` updated |
| **Regression 2** | `klaticrete-diagnostic-job-vrk4b` | Controlled `gcloud run jobs execute` (Post-dataEditor removal) | `<ADMIN_EMAIL>` | **SUCCESS** (exit 0) | `diag_live_pw_20261015_061032` | Duration: 1237ms, Ingested cleanly |
| **Regression 3** | `klaticrete-diagnostic-job-cr8m9` | Controlled Cloud Scheduler trigger (Post-job-invoker grant) | `klaticrete-runner@...` | **SUCCESS** (exit 0) | `diag_live_pw_20261015_061510` | Verified resource-level invoker |
| **Final Test** | `klaticrete-diagnostic-job-smm6b` | Controlled Cloud Scheduler trigger (Fully hardened state) | `klaticrete-runner@...` | **SUCCESS** (exit 0) | `diag_live_pw_20261015_061826` | `v_latest_website_health`: Healthy (0 err, 0 fail) |

### Cloud Logging Verification
Logs inspected from Cloud Logging (`resource.type="cloud_run_job" AND resource.labels.job_name="klaticrete-diagnostic-job"`):
```text
[INFO] Execution klaticrete-diagnostic-job-smm6b has completed successfully.
[INFO] Container called exit(0).
[INFO] BigQuery read-back verified successfully.
```

---

## E. Final Milestone Table

| Milestone | Status | Evidence & Verification Reference |
| :--- | :---: | :--- |
| **$5.00 Monthly Budget Alert** | **VERIFIED** | Budget `<BUDGET_ID>` verified active under account `<BILLING_ACCOUNT_ID>` with project filter `projects/<GCP_PROJECT_NUMBER>` and thresholds at 50%, 80%, 100%. |
| **BigQuery Dataset-Level Narrowing** | **VERIFIED** | Dataset `klaticrete_website_bi` access list verified with `WRITER` for `klaticrete-runner`. Project-level `roles/bigquery.dataEditor` confirmed removed. Multiple live ingestion runs verified successful. |
| **Cloud Run Job-Level Narrowing** | **VERIFIED** | Job `klaticrete-diagnostic-job` IAM policy verified with `roles/run.invoker` for `klaticrete-runner`. Project-level `roles/run.invoker` confirmed removed. Invocations `cr8m9` and `smm6b` verified successful. |
| **Scheduled Execution Verification** | **VERIFIED** | Natural cron invocation fired at `2026-10-15T06:00:00Z` (`klaticrete-diagnostic-job-n2sht`) and completed with `EXECUTION_SUCCEEDED`. Scheduler `status: {}` (HTTP 200). Next trigger: `2026-10-15T12:00:01Z`. |
| **Diagnostic Runner Reliability** | **VERIFIED** | Autonomous Playwright Chromium audits, JSON schema validation, BigQuery batch load jobs, and read-back queries succeed consistently. |
| **Curated BigQuery Views & Grain** | **VERIFIED** | All 6 views (`v_website_health_command_center`, `v_latest_website_health`, `v_issues_and_reliability`, `v_performance_intelligence`, `v_technical_diagnostics`, `v_url_coverage_trends`) verified operational. |
| **Connected Sheets Data Source** | **VERIFIED** | BigQuery dataset and underlying views remain fully accessible to connected clients. Displayed sheet values update upon standard manual or scheduled refresh. |

---

## F. Remaining Risks and Next Actions

1. **Budget Currency Enforcement**: The budget amount is denominated in `INR` (₹425.00) because Google Cloud enforces currency parity with the billing account. If exchange rates fluctuate drastically, the ₹425 value can be periodically re-pegged to the prevailing $5.00 USD rate.
2. **Third-Party Client-Side Request Failures**: During multi-URL audits of product and contact pages, third-party marketing tags (`/ccm/collect`, `/rmkt/collect/`) occasionally return client-side network errors, correctly surfacing as `failed_request_count > 0` in telemetry.
3. **Google Sheets Manual Refresh**: Connected Sheets caches data in spreadsheet cells. Users viewing the dashboard must click **Refresh** on the Connected Sheet toolbar in Google Sheets (or set up a scheduled refresh in Google Sheets under `Data` > `Data connectors` > `Schedule refresh`) to see the latest BigQuery test runs.
