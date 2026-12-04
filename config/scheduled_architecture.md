# Klaticrete Live Website BI — Scheduled Execution Architecture & Cost Audit

## 1. Local Standalone Runner Implementation & Verification

The interactive `chrome-devtools-mcp` session has been successfully decoupled from the execution pipeline. The new standalone runner is implemented in [`src/standalone_runner.py`](file:///d:/klaticrete/Websitebi/src/standalone_runner.py).

### Verified Local Execution Cycle:
1. **Autonomous Browser Automation**: Launches Playwright Chromium headless with `--no-sandbox` and `--disable-dev-shm-usage`.
2. **Telemetry Capture**: Hooks console error listeners, failed HTTP request listeners, status code distribution, navigation timing from `window.performance`, and DOM dimension inspection.
3. **Validation**: Validates output directly against [`schemas/diagnostic-report.schema.json`](file:///d:/klaticrete/Websitebi/schemas/diagnostic-report.schema.json).
4. **Idempotent Ingestion**: Ingests test run, findings, and issues into BigQuery dataset `klaticrete_website_bi` using batch load jobs (`load_table_from_json`).
5. **Read-back Verification**: Queries BigQuery directly to confirm record insertion and verifies `v_latest_website_health` immediately selects the fresh run.

### Verification Run Evidence:
- **Test Run ID**: `diag_live_pw_20261015_041209`
- **Timestamp**: `2026-10-15T04:12:09Z` (strictly UTC)
- **Duration**: `1.39s` (1389.2ms)
- **Status**: `Healthy` (0 console errors, 0 failed requests)
- **BigQuery Read-back**: Verified in `test_runs` and `v_latest_website_health` (Freshness: `1 min ago`, ClampedHours: `0h`).

---

## 2. Cloud Deployment Prerequisites Assessment

An inspection was conducted against Google Cloud project `martech-end-to-end-bi-project`:

### 2.1 Billing Status
- Command: `gcloud billing projects describe martech-end-to-end-bi-project`
- **Status**:
  ```yaml
  billingAccountName: ''
  billingEnabled: false
  projectId: martech-end-to-end-bi-project
  ```
- **Finding**: Billing is currently **DISABLED**. The project operates strictly within the BigQuery Sandbox and Google Cloud Free Tier.

### 2.2 APIs Enabled
- BigQuery API (`bigquery.googleapis.com`): **ENABLED**
- Cloud Logging API (`logging.googleapis.com`): **ENABLED**
- Cloud Storage API (`storage.googleapis.com`): **ENABLED**
- Cloud Run API (`run.googleapis.com`): **DISABLED** (Requires attached billing account)
- Cloud Scheduler API (`cloudscheduler.googleapis.com`): **DISABLED** (Requires attached billing account)
- Artifact Registry API (`artifactregistry.googleapis.com`): **DISABLED** (Requires attached billing account)

### 2.3 IAM & Service Accounts
- Dedicated Service Account: `klaticrete-runner@<PROJECT_ID>.iam.gserviceaccount.com` exists.
- Current IAM Roles: `roles/logging.logWriter`.
- Required Roles for Cloud Run / Scheduled execution:
  - `roles/bigquery.dataEditor` (to write to dataset `klaticrete_website_bi`)
  - `roles/bigquery.jobUser` (to run batch load jobs)
  - `roles/run.invoker` (for Cloud Scheduler to trigger the Cloud Run Job)
  *(Per user guidelines, no IAM roles were modified without prior approval).*

### 2.4 Browser Dependencies & Container Sizing
- Linux container requires OS packages: `libnss3`, `libatk1.0-0`, `libatk-bridge2.0-0`, `libcups2`, `libxcomposite1`, `libxdamage1`, `libxrandr2`, `libgbm1`, `libpango-1.0-0`, `libasound2`.
- Packaged using official base image: `mcr.microsoft.com/playwright/python:v1.44.0-jammy`.
- **Minimum Job Allocation**: **1 vCPU and 2 GiB RAM** to prevent Out-Of-Memory (OOM) browser kills when evaluating dynamic third-party scripts.

---

## 3. Official Pricing & Cost Estimate Analysis

### 3.1 Cloud Run Jobs Pricing (Official Tier 1 Rates — e.g., `us-central1`)
> [!IMPORTANT]
> Cloud Run Jobs are billed on active execution time (vCPU-seconds and GiB-seconds) from container launch to termination, rounded up to the nearest 100ms. Request-based Cloud Run free tiers do NOT apply to jobs, though a shared pool of 180,000 vCPU-seconds and 360,000 GiB-seconds exists across the billing account if billing is active.

#### Usage Profile (Schedule: `0 */6 * * *` = 4 runs/day = 120 runs/month):
- Execution time per run: ~20 seconds (including container startup, network crawl, BigQuery ingestion).
- Monthly runtime: 120 runs × 20 seconds = **2,400 seconds/month**.
- vCPU allocation: 1 vCPU → **2,400 vCPU-seconds / month**.
- Memory allocation: 2 GiB → **4,800 GiB-seconds / month**.

#### Cost Calculation:
| Resource | Unit Rate (Tier 1) | Consumption | Monthly Cost |
| :--- | :--- | :--- | :--- |
| **Cloud Run Job vCPU** | $0.00002400 / vCPU-sec | 2,400 vCPU-sec | **$0.0576** |
| **Cloud Run Job Memory** | $0.00000250 / GiB-sec | 4,800 GiB-sec | **$0.0120** |
| **Cloud Scheduler** | 3 free jobs / billing account ($0.10/job thereafter) | 1 cron job | **$0.00** ($0.10 if quota exceeded) |
| **Artifact Registry** | $0.10 / GB / month (first 0.5 GB free) | ~0.8 GB container | **$0.03 – $0.05** |
| **BigQuery Ingestion** | Batch Load Jobs (`load_table_from_json`) | 120 loads / month | **$0.00 (Always Free)** |
| **BigQuery Active Storage** | $0.02 / GB / month (first 10 GB free) | < 10 MB total | **$0.00 (Always Free)** |
| **BigQuery Query Data Scanned** | $6.25 / TB (first 1 TB free) | < 100 MB / month | **$0.00 (Always Free)** |
| **Egress Network (Internet)** | 100 GB / month free | ~600 MB / month | **$0.00 (Always Free)** |
| **Cloud Logging Ingestion** | 50 GiB / month free | < 5 MB / month | **$0.00 (Always Free)** |
| **Total Estimated Cloud Run Monthly Cost** | — | — | **~$0.10 to $0.25 / month** (or **$0.00** if within shared billing account free-tier) |

---

## 4. Architectural Comparison: Cloud Run Jobs vs. GitHub Actions

Since `martech-end-to-end-bi-project` currently has `billingEnabled: false`, Cloud Run Jobs cannot be provisioned without attaching a billing account. Below is the comparative evaluation:

| Dimension | Option A: GCP Cloud Run Jobs + Cloud Scheduler | Option B: GitHub Actions Scheduled Runner (Recommended) |
| :--- | :--- | :--- |
| **Billing Requirement** | **Requires active GCP billing account attached** to enable Cloud Run & Cloud Scheduler APIs. | **Requires ZERO billing changes on GCP**. Operates seamlessly with the BigQuery Sandbox. |
| **Monthly Cost** | **$0.00 to $0.25 / month** | **$0.00 / month** (Uses 120 / 2,000 free GitHub Actions minutes). |
| **Execution Trigger** | Native GCP Cloud Scheduler (`0 */6 * * *`). | GitHub Actions cron scheduler (`0 */6 * * *`). |
| **Security & IAM** | Service Account invoked by Cloud Scheduler. | Short-lived OIDC tokens via **Workload Identity Federation (WIF)** or GitHub Encrypted Secrets. |
| **Artifacts & Images** | Requires building & storing container image in Artifact Registry. | Runs natively in GitHub's Ubuntu environment with cached Playwright browser. |
| **Maintenance** | Container image updates for browser versions. | Managed directly via Git repository workflow. |

---

## 5. End-to-End Operational Milestones

```mermaid
flowchart TD
    subgraph Trigger
        A[Scheduled Trigger\nCron: 0 */6 * * *]
    end
    subgraph Execution
        B[Autonomous Playwright Runner\nsrc/standalone_runner.py]
    end
    subgraph Ingestion
        C[BigQuery Batch Load\nload_table_from_json]
    end
    subgraph Verification
        D[Curated BigQuery Views\nv_latest_website_health]
    end
    subgraph Presentation
        E[Google Sheets Connected Sheets\nDashboard]
    end

    A -->|Dispatches| B
    B -->|Audits https://myklaticrete.com/| B
    B -->|Generates & Validates JSON| C
    C -->|Persists test_runs, findings, issues| D
    D -->|Refreshes query cache| E
```

### Milestone Breakdown:
- [x] **IMPLEMENTED & LOCALLY VERIFIED**: Standalone browser runner ([`src/standalone_runner.py`](file:///d:/klaticrete/Websitebi/src/standalone_runner.py)), schema validation, dry-run ingestion, BigQuery batch loading, and direct read-back verification.
- [x] **IMPLEMENTED**: Container build files ([`Dockerfile`](file:///d:/klaticrete/Websitebi/Dockerfile), [`.dockerignore`](file:///d:/klaticrete/Websitebi/.dockerignore), [`requirements.txt`](file:///d:/klaticrete/Websitebi/requirements.txt)).
- [x] **IMPLEMENTED**: GitHub Actions scheduled workflow with Workload Identity Federation ([`.github/workflows/scheduled_diagnostic.yml`](file:///d:/klaticrete/Websitebi/.github/workflows/scheduled_diagnostic.yml)).
- [x] **VERIFIED ON LIVE BIGQUERY**: Fresh Playwright run `diag_live_pw_20261015_041209` ingested into `martech-end-to-end-bi-project.klaticrete_website_bi` and successfully verified in `v_latest_website_health`.
- [ ] **AWAITING USER APPROVAL**: Attaching billing account to GCP project `martech-end-to-end-bi-project` to deploy Cloud Run Job / Cloud Scheduler, OR linking repository to GitHub to enable scheduled GitHub Actions runner.
