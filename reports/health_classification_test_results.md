# Test Results Report: Website Health Classification & Regression Suite

**Timestamp**: 2026-10-15T10:50:23Z (2026-10-15 16:20:23 IST)  
**Project**: Klaticrete Live Website BI (`martech-end-to-end-bi-project`)  
**Workspace**: `D:\klaticrete\Websitebi`  
**Execution Environment**: Python 3.13.14, pytest 9.1.1, Windows (x64)

---

## 1. Executive Summary

| Test Category | Total Items | Passed | Failed | Skipped | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Existing Test Baseline** | 32 | 32 | 0 | 0 | **PASSED (100%)** |
| **Phase C Mandatory Scenario Tests** | 14 | 14 | 0 | 0 | **PASSED (100%)** |
| **Total Test Suite** | **46** | **46** | **0** | **0** | **ALL PASSED (100%)** |

All 46 unit and scenario tests passed cleanly in 17.75 seconds. Zero regressions occurred in timezone conversion, BigQuery serialization, idempotency, or issue registry lifecycle management.

---

## 2. Phase C Mandatory Scenario Test Results

The 14 scenarios required by Section 10 (Phase C) were implemented in `tests/test_health_classifier.py` and validated:

| # | Scenario Description | Expected Classification & Status | Actual Result | Status |
| :-: | :--- | :--- | :--- | :---: |
| **1** | **Main document returns server error (HTTP 500)** | `CORE_RELIABILITY`, `CRITICAL`, overall: `CRITICAL`, priority `P0`. | Classified as `CORE_RELIABILITY` (`CRITICAL`), overall `CRITICAL`, priority `P0`. | **PASS** |
| **2** | **Main document loads cleanly with no material issues** | Core `HEALTHY`, Marketing `HEALTHY`, overall: `HEALTHY`. | Overall `HEALTHY`, 0 findings, all categories healthy. | **PASS** |
| **3** | **Core page loads, but GA4 collection request fails** | `MARKETING_MEASUREMENT`, `HIGH`/`MEDIUM`, overall: `HEALTHY_WITH_WARNINGS` (NEVER `CRITICAL`). | Overall `HEALTHY_WITH_WARNINGS`, core reliability `HEALTHY`. | **PASS** |
| **4** | **Core page loads, but advertising remarketing tag fails** | `MARKETING_MEASUREMENT`, `MEDIUM`, priority `P2`, overall: `HEALTHY_WITH_WARNINGS`. | Overall `HEALTHY_WITH_WARNINGS`, core reliability `HEALTHY`. | **PASS** |
| **5** | **Consent-management script fails (`/ccm/collect`)** | `MARKETING_MEASUREMENT`, `MEDIUM`, priority `P2`, overall: `HEALTHY_WITH_WARNINGS`. | Overall `HEALTHY_WITH_WARNINGS`, core reliability `HEALTHY`. | **PASS** |
| **6** | **Important user journey fails functional check** | `CORE_RELIABILITY`, `HIGH`, priority `P1`, overall: `DEGRADED`. | Overall `DEGRADED`, priority `P1`, form failure captured. | **PASS** |
| **7** | **Third-party request fails without evidence of impact** | `CONTENT_OR_CONFIGURATION`/`UNKNOWN`, `LOW`, overall: `HEALTHY_WITH_WARNINGS`. | Overall `HEALTHY_WITH_WARNINGS`, core reliability `HEALTHY`. | **PASS** |
| **8** | **Performance metric is unavailable (None)** | Metric returns `None`, no fabricated data, no crash. | Returns `None`, overall health evaluates cleanly. | **PASS** |
| **9** | **SEO metadata missing (meta description, h1)** | `SEO`, `LOW`, priority `P2`/`P3`, overall: `HEALTHY_WITH_WARNINGS`. | Overall `HEALTHY_WITH_WARNINGS`, SEO warnings reported. | **PASS** |
| **10** | **Accessibility issue detected (missing alt, labels)** | `ACCESSIBILITY`, `LOW`/`MEDIUM`, priority `P2`/`P3`, overall: `HEALTHY_WITH_WARNINGS`. | Overall `HEALTHY_WITH_WARNINGS`, accessibility warnings reported. | **PASS** |
| **11** | **Same issue appears on multiple distinct URLs** | Registry records multiple `affected_urls` and increments `occurrence_count`. | `occurrence_count=2`, both URLs merged, timestamps preserved. | **PASS** |
| **12** | **Insufficient evidence / navigation timeout** | Main navigation failure recorded as `CRITICAL` with explicit timeout reason. | Overall `CRITICAL`, explicit timeout reason recorded. | **PASS** |
| **13** | **Existing issue resolved via verified retesting** | Issue status transitions to `resolved`, not active, `last_verified_at` set. | Status is `resolved`, resolution notes appended. | **PASS** |
| **14** | **Identical input evidence produces identical output** | Deterministic repeatable classifications across multiple iterations. | Repeated runs yielded identical categories, severities, and reasons. | **PASS** |

---

## 3. Regression Suite Verification

The 32 baseline tests across all existing modules remain 100% green:

- `tests/test_bigquery_writer.py` (2/2 PASSED)
- `tests/test_issue_registry.py` (5/5 PASSED)
- `tests/test_normalize_report.py` (9/9 PASSED)
- `tests/test_sheets_writer.py` (5/5 PASSED)
- `tests/test_standalone_runner.py` (2/2 PASSED)
- `tests/test_timezone_handling.py` (9/9 PASSED)

---

## 4. Reproducibility Command

To execute the entire test suite locally:
```powershell
.venv\Scripts\pytest.exe -v
```
To run only the 14 new health classification scenario tests:
```powershell
.venv\Scripts\pytest.exe tests/test_health_classifier.py -v
```
