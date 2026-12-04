# WebsiteBI — Autonomous Website Reliability & MarTech BI Pipeline

Autonomous, serverless synthetic diagnostic data pipeline and business intelligence platform built with **Python**, **Playwright (Headless Chromium)**, **Docker**, **Google Cloud Run Jobs**, **Cloud Scheduler**, **Google BigQuery**, and **Connected Sheets / Looker Studio**.

---

## Project Description

Traditional uptime monitors only check whether a URL returns `HTTP 200 OK`, missing silent customer-facing failures—such as broken CMS redirects serving raw image files instead of HTML product catalogs, JavaScript runtime errors breaking interactive forms, or missing SEO metadata—while simultaneously triggering false-positive alerts when third-party ad/analytics beacons are blocked by browser consent policies.

**WebsiteBI** solves this by executing real headless Chromium browser audits on an automated 6-hour serverless schedule, validating raw telemetry against strict JSON Schemas, classifying every anomaly through an **Evidence-Based Health Classification Engine**, tracking stateful issue lifecycles in **BigQuery**, and powering self-serve **Indian Standard Time (IST)** BI dashboards.

---

## What It Does

1. **Scheduled Headless Browser Auditing (`standalone_runner.py`)**
   - Runs containerized Playwright Chromium inside scale-to-zero **Cloud Run Jobs** every 6 hours via **Cloud Scheduler**.
   - Captures HTTP status codes, complete redirect chains, response `Content-Type` headers, browser console errors, failed network requests, navigation latency, DOM/accessibility signals, and SEO metadata across key website routes.
2. **Evidence-Based Health Classification (`health_classifier.py`)**
   - Categorizes findings across 5 domains—**`CORE_RELIABILITY`**, **`MARKETING_MEASUREMENT`**, **`PERFORMANCE`**, **`SEO`**, and **`ACCESSIBILITY`**—with **`P0`–`P3` business prioritization**.
   - Distinguishes HTTP transport success (`200 OK`) from actual HTML document delivery, catching silent failures (e.g., expected web pages redirecting to static media files as `P1 / DEGRADED`) alongside broken `404`/`5xx` routes (`P0 / CRITICAL`).
   - Isolates consent-gated or client-aborted third-party tracking beacons (`GA4`, Google Ads remarketing, CMP endpoints) as non-critical warnings (`P2`/`P3`), preventing false-positive site outage alerts.
3. **Validated, Redacted & Deduplicated Data Warehouse (`normalize_report.py`, `issue_registry.py`, `bigquery_writer.py`)**
   - Enforces Draft 2020-12 JSON Schema validation and automatically redacts sensitive tokens, cookies, and API keys prior to persistence.
   - Generates deterministic SHA-based issue keys (`ISSUE-CAT-HASH`) to track *first seen*, *last seen*, *occurrence counts*, and *resolution status* across runs without creating duplicate tickets.
4. **IST-Standardized BI & Reporting Layer (`create_bq_views.py`)**
   - Preserves immutable UTC audit logs in partitioned BigQuery tables while exposing curated SQL reporting views standardized to **`Asia/Kolkata` (IST, UTC+05:30)** for Google Connected Sheets and Looker Studio.

---

## How It Benefits

### Technical Benefits
- **Detects Silent User-Journey Breakage:** Inspects full redirect chains, MIME types, rendered DOM state, and runtime JS exceptions that basic ping monitors miss.
- **Eliminates Alert Fatigue:** Separates true core reliability failures (`P0`/`P1`) from harmless Consent Mode v2 or headless ad-beacon aborts (`P2`/`P3`).
- **Idempotent & Audit-Ready Architecture:** Deterministic issue hashing, JSON Schema gatekeeping, partitioned BigQuery storage, and batch load jobs guarantee clean, duplicate-free historical trends.
- **Production Resilience & Test Coverage:** Backed by **53 automated `pytest` unit and regression scenarios**, least-privilege IAM, and immutable container image digests for `<10s` rollbacks.

### Financial & Business Benefits
- **~99% Lower Infrastructure Cost (`< $0.10/month`):** Scale-to-zero Cloud Run Jobs and free BigQuery batch load jobs replace commercial synthetic monitoring, technical SEO, and MarTech tag-auditing SaaS tools that typically cost hundreds of dollars per month.
- **Zero BI Seat Licensing Costs:** Uses native **Google Connected Sheets** (automated 6-hour scheduled refresh) and **Looker Studio** directly over BigQuery with zero per-user license fees.
- **Protects Paid Media & Conversion Funnels:** Surfaces broken or misdirected high-intent landing pages early, preventing wasted ad spend on dead routes.
- **Reduces Engineering Triage Overhead:** Delivers pre-prioritized (`P0`–`P3`) root-cause diagnostics and actionable remediation steps with ready-to-read IST timestamps.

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
├── Dockerfile                          # Playwright Chromium container for Cloud Run Jobs
├── README.md                           # Main documentation
├── apps_script/
│   └── Code.gs                         # Google Apps Script webhook integration
├── config/
│   ├── README.md                       # Google Sheets setup & ADC documentation
│   ├── looker_studio_spec.md           # Full Looker Studio 5-page specification
│   └── scheduled_architecture.md       # Cloud Scheduler + Cloud Run architecture spec
├── fixtures/
│   └── sample_diagnostic_report.json   # Synthetic diagnostic report fixture
├── reports/                            # Architecture, IST audit & deployment gate reports
├── schemas/
│   └── diagnostic-report.schema.json   # Draft 2020-12 versioned JSON schema
├── scripts/
│   └── inspect_bq.py                   # BigQuery dataset & view inspector
├── src/
│   ├── __init__.py
│   ├── bigquery_writer.py              # BigQuery dataset, tables, and batch loads
│   ├── cli.py                          # Unified CLI (validate, ingest to BQ or Sheets)
│   ├── create_bq_views.py              # Deploys curated IST BigQuery reporting views
│   ├── generate_looker_links.py        # Looker Studio Linking API URL generator
│   ├── health_classifier.py            # Evidence-based 5-domain Health Classification Engine
│   ├── issue_registry.py               # Issue lifecycle & URL inventory state
│   ├── normalize_report.py             # Schema validation, redaction & normalization
│   ├── provision_sheet.py              # Automated Google Sheet provisioner
│   ├── sheets_writer.py                # Google Sheets integration with bounded retries
│   └── standalone_runner.py            # Autonomous Playwright Chromium diagnostic runner
└── tests/
    ├── __init__.py
    ├── test_bigquery_writer.py         # BigQuery dry-run and idempotency tests
    ├── test_health_classifier.py       # 21 classification, delivery & telemetry scenarios
    ├── test_issue_registry.py          # Issue lifecycle, repeated observations & retests
    ├── test_normalize_report.py        # Schema, timestamps, redaction & empty findings
    ├── test_sheets_writer.py           # Sheets dry-run, idempotency & retry logic
    ├── test_standalone_runner.py       # End-to-end runner & validation tests
    └── test_timezone_handling.py       # UTC-to-IST boundary & idempotency tests
```

---

