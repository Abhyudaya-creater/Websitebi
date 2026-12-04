# Design Document: Evidence-Based Website Health Classification & Marketing Intelligence

**Author**: Senior Site Reliability Engineer, Technical SEO Specialist, Marketing Analytics Engineer, and BI Product Architect  
**Project**: Klaticrete Live Website BI (`martech-end-to-end-bi-project`)  
**Workspace**: `D:\klaticrete\Websitebi`  
**Date**: 2026-10-15  
**Status**: DRAFT / APPROVED FOR LOCAL IMPLEMENTATION (Phase 3)

---

## 1. Executive Summary & Problem Statement

### 1.1 The Existing Flaw in Health Scoring
In the current deployed BigQuery views (`v_website_health_command_center`, line 54), health status is evaluated using a naive count:
```sql
CASE
  WHEN r.failed_request_count > 0 THEN 'Critical'
  WHEN r.console_error_count > 0 THEN 'Warning'
  WHEN r.run_status = 'SUCCESS' THEN 'Healthy'
  ELSE 'Unknown'
END AS health_status
```
**Consequences:**
1. **False Criticals**: A single failed third-party marketing tag (e.g., Google Ads Remarketing `/rmkt/collect/18078917180/`, Cookie Consent `/ccm/collect`, or a GA4 beacon timeout) immediately marks the entire website as **`Critical`**, even when the homepage, dealer locator, and product categories load in under 1.5 seconds and work flawlessly.
2. **Category Conflation**: Network failures, JavaScript errors, SEO gaps, accessibility issues, and measurement outages are lumped into monolithic counts without distinguishing core user availability from auxiliary telemetry.
3. **Missing Explanations**: Stakeholders seeing `Critical` or `Warning` cannot ascertain *why* the status was assigned or *what* remediation action is required.
4. **Distorted Prioritization**: Marketing tracking glitches appear equally or more urgent than genuine broken customer journeys.

### 1.2 Primary Objective
Build an evidence-based classification engine and structured model that:
1. Distinguishes **Core Website Reliability** from **Marketing Measurement**, **Performance**, **SEO**, and **Accessibility**.
2. Evaluates evidence deterministically with explicit confidence and reproducibility rules.
3. Never allows marketing measurement failures alone to trigger a `CRITICAL` site-wide health score.
4. Preserves 100% backward compatibility with existing schemas, Google BigQuery views, Connected Sheets, and Looker Studio.

---

## 2. Taxonomy & Structured Classification Model

### 2.1 Primary Classification Categories
Every observed finding is assigned to exactly one primary category:

| Category | Definition & Scope | Example Signals |
| :--- | :--- | :--- |
| **`CORE_RELIABILITY`** | Availability, navigability, and core functionality of the primary document and customer journeys. | HTTP 5xx on main page, navigation timeout, blank DOM, broken dealer search form, uncaught fatal application crashes. |
| **`MARKETING_MEASUREMENT`** | Telemetry, analytics collection, advertising conversion tags, pixel beacons, tag managers, and consent collection. | `/ccm/collect`, `/rmkt/collect/`, `google-analytics.com`, `googletagmanager.com`, `facebook.com/tr`, `connect.facebook.net`, `yellowmessenger.com/analytics`. |
| **`PERFORMANCE`** | Lab timing metrics, response latencies, render-blocking scripts, and excessive payload sizes. | TTFB > 1000ms, total load duration > 5000ms, slow third-party scripts (>1500ms), unoptimized assets. |
| **`SEO`** | Search crawler discoverability, indexability directives, structured metadata, canonicalization, and heading hierarchy. | Missing `<title>`, missing `meta[name="description"]`, conflicting `robots` meta tags, invalid `canonical` link, missing `<h1>`. |
| **`ACCESSIBILITY`** | Baseline accessibility markers, assistive technology compatibility, contrast, and form labeling. | Images missing `alt` attributes, `<input>` / `<select>` controls missing accessible labels, missing `html[lang]`, invalid ARIA attributes. |
| **`SECURITY`** | Security configuration, transport layer protocols, HTTP security headers, and mixed-content warnings. | Missing HSTS on production domains, missing CSP/X-Content-Type-Options (treated as config observation, not auto-critical). |
| **`CONTENT_OR_CONFIGURATION`** | Non-critical broken static assets, missing favicons, minor CSS/asset 404s, configuration mismatches. | 404 on non-critical icon/image, missing font asset that falls back safely. |
| **`UNKNOWN`** | Findings with ambiguous evidence or unverified provenance where automated classification cannot safely conclude. | Unclassified network errors on unknown domains, synthetic test harness artifacts. |

### 2.2 Finding Attribute Dimensions

Each finding record carries the following standardized dimensions:

```json
{
  "finding_id": "FINDING-XXXXXX",
  "test_run_id": "diag_live_pw_YYYYMMDD_HHMMSS",
  "issue_key": "ISSUE-<CAT>-<HASH>",
  "category": "MARKETING_MEASUREMENT",
  "severity": "MEDIUM",
  "confidence": "HIGH",
  "evidence_status": "OBSERVED",
  "business_priority": "P2",
  "business_impact": "Google Ads remarketing beacon failed. User browsing continues unaffected, but audience retargeting pool will miss this session.",
  "recommended_action": "Verify Google Ads tag setup in Google Tag Manager and ensure endpoint /rmkt/collect/ is unblocked by WAF.",
  "classification_reason": "Failed request matches known Google Ads remarketing endpoint pattern (/rmkt/collect/). Main page loaded successfully (HTTP 200).",
  "affected_url": "https://myklaticrete.com/",
  "affected_resource": "https://www.google.com/ads/user-lists/18078917180/?random=...",
  "http_status": "0"
}
```

#### Severity Scale
- **`CRITICAL`**: Confirmed core site outage, 5xx on primary navigation, blank render, or broken primary journey.
- **`HIGH`**: Major feature impairment, core measurement suite failure (e.g., GA4 completely unreachable), or fatal script breaking page interactivity.
- **`MEDIUM`**: Secondary marketing tag failure (e.g., remarketing pixel, chatbot analytics), minor SEO metadata omission, or moderate latency bottleneck.
- **`LOW`**: Missing image `alt` text, lazy-loaded image missing explicit dimensions, or non-blocking console warning.
- **`INFO`**: Diagnostic observation, CDN cache hit confirmation, or configuration disclosure.

#### Confidence Scale
- **`HIGH`**: Deterministic direct telemetry (e.g., HTTP status code from network response, browser error event with stack trace).
- **`MEDIUM`**: Inferred from request failure without explicit server status (e.g., browser `net::ERR_FAILED`, client-side timeout).
- **`LOW`**: Heuristic observation or non-standard third-party log message.

#### Evidence Status
- **`OBSERVED`**: Captured during the current single lab test run.
- **`REPRODUCED`**: Observed in 2 consecutive diagnostic runs on the same URL.
- **`CORROBORATED`**: Observed across multiple distinct URLs in the same audit run or confirmed across runs over 24 hours.
- **`UNVERIFIED`**: Reported by external or indirect sources without browser telemetry confirmation.

---

## 3. Overall Website Health Determination Engine

### 3.1 Separate Category Health States
Before calculating overall health, the classifier computes health per category:

| Dimension | Evaluated Checks | Health States |
| :--- | :--- | :--- |
| **Core Reliability** | Main document HTTP status, navigation outcome, page title validity, absence of fatal application crashes. | `HEALTHY`, `DEGRADED`, `CRITICAL`, `UNKNOWN` |
| **Marketing Measurement** | GA4 collection, Google Tag Manager script load, Google Ads remarketing, Meta Pixel, Cookie Consent (`/ccm/collect`). | `HEALTHY`, `HEALTHY_WITH_WARNINGS`, `DEGRADED`, `UNKNOWN` |
| **Performance** | TTFB, DOMContentLoaded, duration, slow resource bottlenecks (>1500ms). | `HEALTHY`, `HEALTHY_WITH_WARNINGS`, `DEGRADED`, `UNKNOWN` |
| **SEO** | Document `<title>`, `meta[name="description"]`, `meta[name="robots"]`, canonical URL, `<h1>` presence. | `HEALTHY`, `HEALTHY_WITH_WARNINGS`, `DEGRADED`, `UNKNOWN` |
| **Accessibility** | Image `alt` coverage, form control labels, document `html[lang]`. | `HEALTHY`, `HEALTHY_WITH_WARNINGS`, `DEGRADED`, `UNKNOWN` |

### 3.2 Overall Health State Rules

```text
                                 [ Diagnostic Findings ]
                                            │
                                            ▼
                          ┌───────────────────────────────────┐
                          │ Core Document HTTP Status & Load? │
                          └─────────────────┬─────────────────┘
                                            │
                    ┌───────────────────────┴───────────────────────┐
                    ▼                                               ▼
            [ Failure / 5xx ]                                [ Success / 200 ]
                    │                                               │
                    ▼                                               ▼
             Overall: CRITICAL                             Check Findings Categories
                                                                    │
                     ┌──────────────────────────────────────────────┴──────────────────────────────┐
                     ▼                                              ▼                              ▼
          [ Core Journey Broken ]                       [ Only Marketing/SEO/Perf ]           [ No Findings ]
                     │                                              │                              │
                     ▼                                              ▼                              ▼
             Overall: DEGRADED or CRITICAL              Overall: HEALTHY_WITH_WARNINGS         Overall: HEALTHY
```

#### Rule 1: Isolation of Measurement Failures
> **Fundamental Rule**: A marketing measurement failure (`MARKETING_MEASUREMENT`), SEO metadata gap (`SEO`), or minor accessibility issue (`ACCESSIBILITY`) **CANNOT** independently trigger `CRITICAL` overall health.

#### Rule 2: Degradation Criteria
- `DEGRADED` is assigned when:
  - An important non-primary journey or functional component has confirmed failure.
  - Core measurement is completely non-functional across the entire site (e.g., GTM loader 404).
  - Multiple corroborated `HIGH` severity findings affect user experience.

#### Rule 3: Healthy with Warnings Criteria
- `HEALTHY_WITH_WARNINGS` is assigned when:
  - Core reliability is `HEALTHY` (page loads, title valid, journeys intact).
  - One or more non-critical issues are present (e.g., failed `/ccm/collect` beacon, missing meta description, images missing dimensions, single slow third-party resource).

#### Rule 4: Explainability
Every overall health status must output a deterministic `reason` string referencing the exact findings and category breakdown that produced it.

---

## 4. Business Priority Model (`P0` – `P3`)

Prioritization is calculated deterministically from severity, category, affected URL priority, and business impact:

| Priority | Criteria | SLA / Action Expectation | Example |
| :---: | :--- | :--- | :--- |
| **`P0`** | Confirmed critical website availability failure or primary user journey outage. | Immediate notification & same-day remediation. | Homepage 500 Internal Server Error; Dealer Locator form submission crash. |
| **`P1`** | High-impact defect: broken primary analytics attribution (GA4/GTM loader down), dealer locator unable to load maps/dealers. | Resolve within 24–48 hours. | GTM container 404; Google Analytics 4 blocked across all pages. |
| **`P2`** | Meaningful improvement or non-critical defect: auxiliary marketing pixel failure, slow third-party widget, missing SEO meta description. | Schedule in current sprint / next release. | Google Ads remarketing `/rmkt/collect/` failure; 51 images missing dimensions. |
| **`P3`** | Low-risk enhancement or informational observation: missing image alt on decorative icons, non-blocking console log. | Backlog / opportunistic improvement. | Chatbot analytics warning (`uid not found`); minor accessibility contrast warning. |

---

## 5. Architectural Integration & Backward Compatibility

### 5.1 Python Architecture
```text
src/
├── health_classifier.py     <-- [NEW] Core classification logic, taxonomy, and rules
├── standalone_runner.py     <-- [EXTENDED] Captures SEO & Accessibility signals, delegates classification
├── normalize_report.py      <-- [EXTENDED] Maps classified findings to FindingRecord (preserves schema)
├── issue_registry.py        <-- [PRESERVED] Tracks lifecycle, occurrence, and multi-URL aggregation
└── bigquery_writer.py       <-- [PRESERVED] Ingests records into BigQuery tables
```

### 5.2 BigQuery Table & View Compatibility
- **`findings` table**: Preserves the 15 standard columns. New classification data is cleanly mapped into `category`, `severity`, `confidence`, and structured `suggested_action` / `description` without altering BigQuery table column definitions.
- **`test_runs` table**: Preserves 14 standard columns.
- **`v_test_runs_ist`**: Preserves all 20 columns (14 standard + 6 IST columns).
- **Curated Reporting Views**: Backward compatibility preserved. Future view updates will replace the naive `failed_request_count > 0` condition with classified health status without breaking column contracts.

---

## 6. Implementation Plan & Safeguards

1. **Local Implementation Only**: All changes are made to local files (`src/health_classifier.py`, `src/standalone_runner.py`, `src/normalize_report.py`, `tests/test_health_classifier.py`).
2. **Zero Production Risk**: No DDL, no BigQuery view replacements, no Cloud Run deployments, no Cloud Scheduler edits.
3. **Automated Test Validation**: 14 mandatory scenario tests covering all edge cases.
4. **5-URL Evaluation**: Local headless diagnostic run on the 5 target URLs with detailed evidence reporting.
