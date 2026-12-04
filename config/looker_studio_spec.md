# Looker Studio BI Dashboard Specification — Klaticrete Live Website BI

- **GCP Project**: `martech-end-to-end-bi-project` (`<GCP_PROJECT_NUMBER>`)
- **Central Data Store**: Google BigQuery (`martech-end-to-end-bi-project.klaticrete_website_bi`)
- **Target Report Name**: `Klaticrete Live Website BI`

---

## 1. Verified BigQuery Tables & Schema Baseline

The central BigQuery dataset is live and partitioned. All schemas, types, and record counts have been directly verified via BigQuery metadata:

| Table Name | Partitioning | Mode | Verified Row Count | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **`test_runs`** | DAY on `test_timestamp` | Immutable | 3 rows | Test execution records (`test_run_id`, duration, error counts, status) |
| **`findings`** | DAY on `detected_at` | Immutable | 14 rows | Granular findings per test run (console errors, HTTP failures, evidence) |
| **`issue_register`** | None | Snapshot (Upsert) | 7 rows | Deduplicated issue lifecycle register (`occurrence_count`, status, actions) |
| **`url_inventory`** | None | Config | 1 row | Target URL registry (`priority`, `enabled`, `last_tested_at`) |

> [!NOTE]
> **Data Provenance & Synthetic Flag**:
> * `test_001` is a temporary connectivity test row (excluded by views).
> * `diag_klaticrete_20261015_022206` and `diag_klaticrete_run_live_002` are synthetic lab diagnostics collected via headless Chrome DevTools. They represent baseline lab test runs, not aggregate production real-user monitoring (RUM).

---

## 2. Curated BigQuery Views for the 5 Dashboard Pages

To guarantee data correctness, prevent join-multiplication bugs, and enforce exact metric grains, 5 curated SQL views have been created directly inside BigQuery:

```text
martech-end-to-end-bi-project.klaticrete_website_bi
├── v_website_health_command_center  (Page 1)
├── v_issues_and_reliability         (Page 2)
├── v_performance_intelligence       (Page 3)
├── v_technical_diagnostics          (Page 4)
└── v_url_coverage_trends            (Page 5)
```

---

## 3. Page-by-Page Dashboard Architecture

### Page 1: Website Health Command Center
* **Primary BigQuery Source**: `v_website_health_command_center`
* **Grain**: 1 row per test run.
* **Header Scorecards**:
  * **Latest Test Timestamp**: `MAX(test_timestamp)` with data freshness indicator (`hours_since_test`).
  * **Overall Health Badge**: `health_status` (`Healthy` / `Critical` / `Warning`).
  * **Active Issues Count**: `active_issues_count` (distinct issues with `status in ('open', 'reopened')`).
  * **Critical & High Severity Issues**: `critical_high_issues_count`.
  * **Console Error Count (Latest Run)**: `console_error_count`.
  * **Failed Request Count (Latest Run)**: `failed_request_count`.
* **Charts & Tables**:
  * **Recent Diagnostic Runs Table**: `test_run_id`, `test_timestamp`, `duration_seconds`, `console_error_count`, `failed_request_count`, `health_status`.
* **Disclosures**: Label indicating `Browser lab test executed via headless Chrome DevTools MCP. Not continuous Real-User Monitoring (RUM).`
* **Filters**: Date range filter, Target URL dropdown (`tested_url`), Device Profile (`desktop`/`mobile`).

---

### Page 2: Issues & Reliability
* **Primary BigQuery Source**: `v_issues_and_reliability`
* **Grain**: 1 row per deduplicated tracked issue.
* **Charts & Visuals**:
  * **Active Issues by Severity**: Bar chart (`critical`, `high`, `medium`, `low`) ordered by `severity_rank`.
  * **Issues by Category**: Donut chart (`javascript`, `network`, `dom`, `performance`, `accessibility`, `seo`).
  * **Recurring Defects Table**:
    * Columns: `issue_key`, `title`, `category`, `severity`, `occurrence_count`, `status`, `first_seen_at`, `last_seen_at`, `days_active`, `affected_urls`, `recommended_action`.
    * Sorting: `occurrence_count` DESC, then `severity_rank` ASC.
* **Filters**: `category`, `severity`, `status` (`open`, `reopened`, `resolved`), `affected_urls`.

---

### Page 3: Performance Intelligence
* **Primary BigQuery Source**: `v_performance_intelligence` (joined with `v_website_health_command_center`)
* **Grain**: Performance observations and timing measurements per run.
* **Charts & Visuals**:
  * **Timing Averages Scorecards**: Average `duration_seconds` across runs.
  * **Slowest Third-Party & Theme Resources**: Bar chart / Table of resource bottlenecks (`title`, `resource_url`, `description`, `severity`).
  * **Observed Latency vs Target**: Benchmark scorecard.
* **Mandatory Lab Disclosure**:
  * Clear callout banner: *"Performance metrics represent synthetic lab conditions recorded during headless browser execution. These do not measure real user connections across varied geographical ISPs."*
* **Filters**: Test Date, Target URL.

---

### Page 4: Technical Diagnostics
* **Primary BigQuery Source**: `v_technical_diagnostics`
* **Grain**: Individual findings per run (immutable audit log).
* **Charts & Visuals**:
  * **Confirmed Console Errors Table**: `detected_at`, `title`, `evidence` (shows exact stack traces and code snippets like `initAll is not defined`), `resource_url`, `suggested_action`.
  * **Network Anomalies & HTTP Status Table**: `detected_at`, `http_status`, `resource_url`, `title`, `description`.
* **Filters**: `source_tool` (`console`, `network`, `lighthouse`, `performance`), `severity`, `category`, `confidence`.

---

### Page 5: URL Coverage & Trends
* **Primary BigQuery Source**: `v_url_coverage_trends`
* **Grain**: 1 row per monitored target URL.
* **Charts & Visuals**:
  * **Coverage Scorecard**: Total Monitored URLs (`COUNT(url)`), URLs Tested Within 24h (`freshness_status = 'Tested within 24h'`).
  * **URL Inventory Status Table**: `url`, `page_type`, `priority`, `enabled`, `test_profile`, `owner`, `last_tested_at`, `freshness_status`, `total_test_runs_count`.
* **Filters**: `priority` (`P0`, `P1`, `P2`), `page_type` (`homepage`, `product`, `calculator`), `enabled`.

---

## 4. Looker Studio Linking API Direct Connect URLs

Clicking each link automatically launches Looker Studio pre-connected to the corresponding BigQuery view:

| Dashboard Page | BigQuery View | 1-Click Launch Link |
| :--- | :--- | :--- |
| **Page 1: Command Center** | `v_website_health_command_center` | [Launch Command Center](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_website_health_command_center&ds.ds0.type=TABLE) |
| **Page 2: Issues & Reliability** | `v_issues_and_reliability` | [Launch Issues & Reliability](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+Issues+%26+Reliability&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_issues_and_reliability&ds.ds0.type=TABLE) |
| **Page 3: Performance** | `v_performance_intelligence` | [Launch Performance Intelligence](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+Performance+Intelligence&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_performance_intelligence&ds.ds0.type=TABLE) |
| **Page 4: Diagnostics** | `v_technical_diagnostics` | [Launch Technical Diagnostics](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+Technical+Diagnostics&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_technical_diagnostics&ds.ds0.type=TABLE) |
| **Page 5: URL Coverage** | `v_url_coverage_trends` | [Launch URL Coverage](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+URL+Coverage+%26+Trends&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_url_coverage_trends&ds.ds0.type=TABLE) |

---

## 5. Security & Permission Assurance
* **BigQuery Access**: `<ADMIN_EMAIL>` possesses `roles/owner` on `martech-end-to-end-bi-project` which grants full query and viewer permissions in Looker Studio.
* **Sharing Configuration**: Reports created via the links above inherit the creator's default private workspace settings. No public access or external domain sharing is enabled.
