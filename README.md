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

