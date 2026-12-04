# Klaticrete Live Website BI — Diagnostic Data Pipeline & Dashboard

Live synthetic diagnostic data pipeline and business intelligence platform for **Klaticrete** (`myklaticrete.com`).

* **GCP Project**: `martech-end-to-end-bi-project`
* **Central Data Store**: Google BigQuery (`martech-end-to-end-bi-project.klaticrete_website_bi`)
* **Spreadsheet ID**: Configured via `GOOGLE_SHEET_ID` in `.env`
* **BI Dashboard**: Looker Studio (`Klaticrete Live Website BI`)

---

## Architecture Overview

```text
+------------------------------+
| Chrome DevTools MCP / Runner |
+------------------------------+
               |
               v
+------------------------------+
|      Diagnostic Report       | (JSON Schema validated)
+------------------------------+
               |
               v
+------------------------------+
|     normalize_report.py      | -> UTC Normalization & Provenance
|                              | -> Sensitive Data Redaction (Tokens/Cookies)
|                              | -> Deterministic Issue Keys (ISSUE-CAT-HASH)
|                              | -> Distinguish Confirmed Defects vs Observations
+------------------------------+
               |
      +--------+--------+
      |                 |
      v                 v
+-------------+   +---------------+
| test_runs   |   | findings      | (Immutable partitioned audit records)
+-------------+   +---------------+
      |                 |
      +--------+--------+
               |
               v
+------------------------------+
|      issue_registry.py       | -> Occurrence Counting
|                              | -> First-Seen / Last-Seen Timeline
|                              | -> Multi-URL Aggregation
|                              | -> Explicit Resolution Lifecycle
+------------------------------+
               |
               v
+--------------------------------------------------------------+
|               Google BigQuery Data Warehouse                 |
|             (klaticrete_website_bi dataset)                  |
|  [test_runs]  |  [findings]  |  [issue_register]  |  [urls]  |
+--------------------------------------------------------------+
               |
       +-------+-------------------------+
       |                                 |
       v                                 v
+-----------------------------+   +-----------------------------+
|    Looker Studio Native     |   |   Google Connected Sheets   |
|   Direct BigQuery Engine    |   |    Real-Time Data Stream    |
+-----------------------------+   +-----------------------------+
```

---

## Repository Structure

```text
.
├── .env                               # Active configuration (ignored by git)
├── .env.example                       # Environment variable template
├── .gitignore                          # Exclusions (.venv, credentials, cache)
├── README.md                           # Main documentation
├── apps_script/
│   └── Code.gs                         # Google Apps Script webhook integration
├── config/
│   ├── README.md                       # Google Sheets setup & ADC documentation
│   └── looker_studio_spec.md           # Full Looker Studio 5-page specification
├── fixtures/
│   └── sample_diagnostic_report.json   # Synthetic fixture matching myklaticrete.com
├── schemas/
│   └── diagnostic-report.schema.json   # Draft 2020-12 versioned JSON schema
├── scripts/
│   └── inspect_bq.py                   # BigQuery dataset & view inspector
├── src/
│   ├── __init__.py
│   ├── bigquery_writer.py              # BigQuery dataset, tables, and batch loads
│   ├── cli.py                          # Unified CLI (validate, ingest to BQ or Sheets)
│   ├── create_bq_views.py              # Deploys the 5 curated Looker Studio views
│   ├── generate_looker_links.py        # Looker Studio Linking API URL generator
│   ├── issue_registry.py               # Issue lifecycle & URL inventory state
│   ├── normalize_report.py             # Schema validation, redaction & normalization
│   ├── provision_sheet.py              # Automated Google Sheet provisioner
│   └── sheets_writer.py                # Google Sheets integration with bounded retries
└── tests/
    ├── __init__.py
    ├── test_bigquery_writer.py         # BigQuery dry-run and idempotency tests
    ├── test_issue_registry.py          # Issue lifecycle, repeated observations & retests
    ├── test_normalize_report.py        # Schema, timestamps, redaction & empty findings
    └── test_sheets_writer.py           # Sheets dry-run, idempotency & retry logic
```

---

## Verified BigQuery Tables & Views

All tables and views reside in `martech-end-to-end-bi-project.klaticrete_website_bi`:

### Core Storage Tables:
1. **`test_runs`**: Partitioned by DAY on `test_timestamp`. Stores run status, duration, error counts, and browser conditions.
2. **`findings`**: Partitioned by DAY on `detected_at`. Immutable log of all console errors, network failures, and audit findings.
3. **`issue_register`**: Current deduplicated issue status, occurrence count, first/last seen timestamps, and remediation actions.
4. **`url_inventory`**: Registry of monitored URLs, priorities, and schedules.

### Curated Views for Looker Studio:
1. **`v_website_health_command_center`**: Page 1 view with health status badges, active issue counts, and data freshness metrics.
2. **`v_issues_and_reliability`**: Page 2 view with severity rank, active flags, occurrence counts, and days active.
3. **`v_performance_intelligence`**: Page 3 view with duration latency and synthetic lab disclosures.
4. **`v_technical_diagnostics`**: Page 4 view joining findings with run environment metadata.
5. **`v_url_coverage_trends`**: Page 5 view tracking monitored URL test frequency and stale thresholds.

---

## Quickstart & CLI Commands

### 1. Run the Unit Test Suite

```bash
python -m pytest -v
```

### 2. Validate a Diagnostic Report

```bash
python -m src.cli validate --file fixtures/sample_diagnostic_report.json
```

### 3. Ingest into BigQuery (Default Destination)

```bash
# Live Ingestion
python -m src.cli ingest --file fixtures/sample_diagnostic_report.json --dest bigquery

# Dry-Run Simulation
python -m src.cli ingest --file fixtures/sample_diagnostic_report.json --dest bigquery --dry-run
```

### 4. Inspect Current BigQuery Tables & Views

```bash
python scripts/inspect_bq.py
```

### 5. Generate Looker Studio Dashboard Links

```bash
python -m src.generate_looker_links
```

---

## Looker Studio 1-Click Launch Links

Clicking any link below opens Looker Studio pre-connected to the verified BigQuery view:

* **[Website Health Command Center](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_website_health_command_center&ds.ds0.type=TABLE)**
* **[Issues & Reliability](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+Issues+%26+Reliability&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_issues_and_reliability&ds.ds0.type=TABLE)**
* **[Performance Intelligence](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+Performance+Intelligence&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_performance_intelligence&ds.ds0.type=TABLE)**
* **[Technical Diagnostics](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+Technical+Diagnostics&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_technical_diagnostics&ds.ds0.type=TABLE)**
* **[URL Coverage & Trends](https://lookerstudio.google.com/reporting/create?r.reportName=Klaticrete+Live+Website+BI+%E2%80%94+URL+Coverage+%26+Trends&ds.ds0.connector=bigQuery&ds.ds0.projectId=martech-end-to-end-bi-project&ds.ds0.datasetId=klaticrete_website_bi&ds.ds0.tableId=v_url_coverage_trends&ds.ds0.type=TABLE)**
