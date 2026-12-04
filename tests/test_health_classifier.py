"""
Comprehensive unit and scenario tests for the Evidence-Based Health Classification Engine.

Covers all 14 mandatory scenarios specified in Phase C:
1. Main document returns a confirmed server error.
2. Main document loads successfully with no material issues.
3. Core page loads, but a GA4 collection request fails.
4. Core page loads, but an advertising collection request fails.
5. A consent-management script fails.
6. An important user journey fails a supported functional check.
7. A third-party request fails without sufficient evidence of impact.
8. A performance metric is unavailable.
9. SEO metadata is missing.
10. An accessibility issue is detected.
11. The same issue appears on multiple URLs.
12. Evidence is insufficient to determine overall health.
13. An existing issue is resolved and should no longer be reported as currently active.
14. Identical input evidence produces identical classifications.
"""

import json
from pathlib import Path
import pytest

from src.health_classifier import (
    BusinessPriority,
    EvidenceStatus,
    FindingCategory,
    FindingClassification,
    FindingConfidence,
    FindingSeverity,
    HealthClassifier,
    OverallHealthAssessment,
    OverallHealthStatus,
)
from src.issue_registry import IssueRecord, IssueRegistry
from src.normalize_report import normalize_report


# ==============================================================================
# Scenario 1: Main document returns a confirmed server error
# ==============================================================================
def test_scenario_01_main_document_server_error():
    """Main document returning HTTP 500 must produce CORE_RELIABILITY, CRITICAL severity, and overall CRITICAL status (P0)."""
    fc = HealthClassifier.classify_failed_request(
        url="https://myklaticrete.com/",
        method="GET",
        http_status=500,
        error_text="Internal Server Error",
        resource_type="document",
        is_main_document=True,
        tested_url="https://myklaticrete.com/",
    )
    assert fc.category == FindingCategory.CORE_RELIABILITY
    assert fc.severity == FindingSeverity.CRITICAL
    assert fc.business_priority == BusinessPriority.P0
    assert "HTTP 500" in fc.business_impact

    # Compute overall health
    assessment = HealthClassifier.compute_overall_health(
        main_document_status=500,
        main_document_error="HTTP 500 Internal Server Error",
        findings=[fc],
        page_title="",
        navigation_succeeded=False,
    )
    assert assessment.overall_status == OverallHealthStatus.CRITICAL
    assert assessment.highest_priority == BusinessPriority.P0
    assert assessment.core_reliability.status == OverallHealthStatus.CRITICAL.value
    assert len(assessment.reasons) > 0


# ==============================================================================
# Scenario 2: Main document loads successfully with no material issues
# ==============================================================================
def test_scenario_02_clean_successful_load():
    """Clean page load with 200 OK and no errors must produce overall HEALTHY status with all categories passing."""
    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[],
        page_title="MYK LATICRETE Tile Adhesive & Stone Fixing Solutions",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value
    assert assessment.marketing_measurement.status == OverallHealthStatus.HEALTHY.value
    assert assessment.performance.status == OverallHealthStatus.HEALTHY.value
    assert assessment.seo.status == OverallHealthStatus.HEALTHY.value
    assert assessment.accessibility.status == OverallHealthStatus.HEALTHY.value
    assert assessment.total_findings == 0


# ==============================================================================
# Scenario 3: Core page loads, but a GA4 collection request fails
# ==============================================================================
def test_scenario_03_ga4_collection_failure_not_critical():
    """GA4 collection endpoint failure must be MARKETING_MEASUREMENT and CANNOT trigger overall CRITICAL."""
    fc = HealthClassifier.classify_failed_request(
        url="https://www.google-analytics.com/g/collect?v=2&tid=G-123456&cid=111.222",
        method="POST",
        http_status=400,
        error_text="Bad Request",
        resource_type="fetch",
        is_main_document=False,
        tested_url="https://myklaticrete.com/",
    )
    assert fc.category == FindingCategory.MARKETING_MEASUREMENT
    assert fc.severity in (FindingSeverity.MEDIUM, FindingSeverity.HIGH)
    assert fc.business_priority in (BusinessPriority.P1, BusinessPriority.P2)
    assert "Google Analytics" in fc.classification_reason

    # Overall health evaluation: MUST NOT be CRITICAL
    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc],
        page_title="MYK Laticrete Homepage",
        navigation_succeeded=True,
    )
    assert assessment.overall_status != OverallHealthStatus.CRITICAL
    assert assessment.overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value
    assert assessment.marketing_measurement.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value


# ==============================================================================
# Scenario 4: Core page loads, but an advertising collection request fails
# ==============================================================================
def test_scenario_04_ad_remarketing_failure_not_critical():
    """Advertising remarketing endpoint (/rmkt/collect/) failure must be MARKETING_MEASUREMENT, P2, and not CRITICAL."""
    fc = HealthClassifier.classify_failed_request(
        url="https://myklaticrete.com/rmkt/collect/18078917180/?random=179075345",
        method="GET",
        http_status=404,
        error_text="Not Found",
        resource_type="image",
        is_main_document=False,
        tested_url="https://myklaticrete.com/",
    )
    assert fc.category == FindingCategory.MARKETING_MEASUREMENT
    assert fc.severity == FindingSeverity.MEDIUM
    assert fc.business_priority == BusinessPriority.P2
    assert "Google Ads" in fc.business_impact or "remarketing" in fc.business_impact.lower()

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc],
        page_title="MYK Laticrete",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value


# ==============================================================================
# Scenario 5: A consent-management script fails
# ==============================================================================
def test_scenario_05_consent_management_failure():
    """Cookie consent collection endpoint (/ccm/collect) failure must be classified as consent telemetry under MARKETING_MEASUREMENT."""
    fc = HealthClassifier.classify_failed_request(
        url="https://myklaticrete.com/ccm/collect?action=consent_update",
        method="POST",
        http_status=500,
        error_text="Internal Server Error",
        resource_type="fetch",
        is_main_document=False,
        tested_url="https://myklaticrete.com/",
    )
    assert fc.category == FindingCategory.MARKETING_MEASUREMENT
    assert fc.severity == FindingSeverity.MEDIUM
    assert fc.business_priority == BusinessPriority.P2
    assert "consent" in fc.business_impact.lower()

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc],
        page_title="MYK Laticrete",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value


# ==============================================================================
# Scenario 6: Important user journey fails a supported functional check
# ==============================================================================
def test_scenario_06_user_journey_form_script_error():
    """Uncaught ReferenceError breaking interactive contact form (initAll is not defined) must be CORE_RELIABILITY, HIGH severity, P1 priority."""
    fc = HealthClassifier.classify_console_error(
        message="Uncaught ReferenceError: initAll is not defined",
        error_name="ReferenceError",
        locations=["https://myklaticrete.com/:56:57"],
        root_cause_evidence="Dynamic loader failed to define initAll before form event listeners invoked it",
        is_confirmed=True,
        tested_url="https://myklaticrete.com/contact-us/",
    )
    assert fc.category == FindingCategory.CORE_RELIABILITY
    assert fc.severity == FindingSeverity.HIGH
    assert fc.business_priority == BusinessPriority.P1
    assert "form" in fc.business_impact.lower()

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc],
        page_title="Contact Us - MYK LATICRETE",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.DEGRADED
    assert assessment.core_reliability.status == OverallHealthStatus.DEGRADED.value
    assert assessment.highest_priority == BusinessPriority.P1


# ==============================================================================
# Scenario 7: A third-party request fails without sufficient evidence of impact
# ==============================================================================
def test_scenario_07_unverified_third_party_request_failure():
    """Third-party unclassified subresource failure must be UNKNOWN or LOW severity and not impact core reliability."""
    fc = HealthClassifier.classify_failed_request(
        url="https://widget.unrelated-cdn.com/assets/badge.png",
        method="GET",
        http_status=404,
        error_text="Not Found",
        resource_type="image",
        is_main_document=False,
        tested_url="https://myklaticrete.com/",
    )
    assert fc.category in (FindingCategory.CONTENT_OR_CONFIGURATION, FindingCategory.UNKNOWN)
    assert fc.severity in (FindingSeverity.LOW, FindingSeverity.INFO)
    assert fc.business_priority == BusinessPriority.P3

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc],
        page_title="MYK Laticrete",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value


# ==============================================================================
# Scenario 8: A performance metric is unavailable
# ==============================================================================
def test_scenario_08_performance_metric_unavailable():
    """When a performance timing entry is None, classifier returns None and does not fabricate metrics or false-fail."""
    fc = HealthClassifier.classify_performance(
        metric_name="time_to_first_byte_ttfb",
        value_ms=None,
        tested_url="https://myklaticrete.com/",
    )
    assert fc is None

    # Overall health should not crash or fail when metrics are absent
    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[],
        page_title="MYK Laticrete",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY


# ==============================================================================
# Scenario 9: SEO metadata is missing
# ==============================================================================
def test_scenario_09_seo_metadata_missing():
    """Missing meta description and missing h1 must be classified as SEO, LOW severity, P2/P3 priority."""
    fc_desc = HealthClassifier.classify_seo("missing_meta_description", tested_url="https://myklaticrete.com/")
    assert fc_desc.category == FindingCategory.SEO
    assert fc_desc.severity == FindingSeverity.LOW
    assert fc_desc.business_priority == BusinessPriority.P2
    assert "meta description" in fc_desc.business_impact.lower()

    fc_h1 = HealthClassifier.classify_seo("missing_h1", tested_url="https://myklaticrete.com/")
    assert fc_h1.category == FindingCategory.SEO
    assert fc_h1.severity == FindingSeverity.LOW
    assert fc_h1.business_priority == BusinessPriority.P3

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc_desc, fc_h1],
        page_title="MYK Laticrete",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS
    assert assessment.seo.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value


# ==============================================================================
# Scenario 10: An accessibility issue is detected
# ==============================================================================
def test_scenario_10_accessibility_issues_detected():
    """Images missing alt attributes and form controls without labels must be ACCESSIBILITY with appropriate severity."""
    fc_alt = HealthClassifier.classify_accessibility("missing_image_alt", count=12, tested_url="https://myklaticrete.com/")
    assert fc_alt.category == FindingCategory.ACCESSIBILITY
    assert fc_alt.severity == FindingSeverity.LOW
    assert "12 image(s) lack alternative text" in fc_alt.business_impact

    fc_labels = HealthClassifier.classify_accessibility("missing_form_labels", count=2, tested_url="https://myklaticrete.com/locate-dealer/")
    assert fc_labels.category == FindingCategory.ACCESSIBILITY
    assert fc_labels.severity == FindingSeverity.MEDIUM
    assert fc_labels.business_priority == BusinessPriority.P2

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc_alt, fc_labels],
        page_title="Locate Dealer",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS
    assert assessment.accessibility.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value


# ==============================================================================
# Scenario 11: The same issue appears on multiple URLs
# ==============================================================================
def test_scenario_11_issue_corroboration_across_multiple_urls():
    """An issue observed across multiple distinct URLs should accumulate affected URLs and increment occurrence count."""
    report_dict_1 = {
        "test_run_id": "diag_run_page1",
        "tested_url": "https://myklaticrete.com/",
        "final_url": "https://myklaticrete.com/",
        "page_title": "Homepage",
        "test_timestamp": "2026-10-15T01:00:00Z",
        "console_errors": [
            {
                "type": "error",
                "error_name": "ReferenceError",
                "message": "Uncaught ReferenceError: initAll is not defined",
                "locations": ["inline:56:57"],
                "confirmed": True,
            }
        ],
        "failed_requests": [],
    }

    report_dict_2 = {
        "test_run_id": "diag_run_page2",
        "tested_url": "https://myklaticrete.com/contact-us/",
        "final_url": "https://myklaticrete.com/contact-us/",
        "page_title": "Contact Us",
        "test_timestamp": "2026-10-15T02:00:00Z",
        "console_errors": [
            {
                "type": "error",
                "error_name": "ReferenceError",
                "message": "Uncaught ReferenceError: initAll is not defined",
                "locations": ["inline:99:11"],
                "confirmed": True,
            }
        ],
        "failed_requests": [],
    }

    norm1 = normalize_report(report_dict_1)
    norm2 = normalize_report(report_dict_2)

    registry = IssueRegistry()
    registry.process_normalized_report(norm1)
    registry.process_normalized_report(norm2)

    issues = registry.get_all_issues()
    assert len(issues) == 1
    issue = issues[0]
    assert issue.occurrence_count == 2
    assert "https://myklaticrete.com/" in issue.affected_urls
    assert "https://myklaticrete.com/contact-us/" in issue.affected_urls
    assert issue.first_seen_at == "2026-10-15T01:00:00Z"
    assert issue.last_seen_at == "2026-10-15T02:00:00Z"


# ==============================================================================
# Scenario 12: Evidence is insufficient to determine overall health
# ==============================================================================
def test_scenario_12_insufficient_evidence_or_navigation_timeout():
    """When navigation fails completely without an HTTP response, status must be CRITICAL/UNKNOWN with explicit failure reason."""
    assessment = HealthClassifier.compute_overall_health(
        main_document_status=None,
        main_document_error="Timeout 30000ms exceeded while navigating to URL",
        findings=[],
        page_title="",
        navigation_succeeded=False,
    )
    assert assessment.overall_status == OverallHealthStatus.CRITICAL
    assert assessment.core_reliability.status == OverallHealthStatus.CRITICAL.value
    assert any("Timeout" in r or "failed" in r for r in assessment.reasons)


# ==============================================================================
# Scenario 13: An existing issue is resolved and should no longer be reported active
# ==============================================================================
def test_scenario_13_issue_resolution_lifecycle():
    """An explicitly resolved issue must transition status to 'resolved' and not remain active."""
    report_dict = {
        "test_run_id": "diag_run_res_001",
        "tested_url": "https://myklaticrete.com/",
        "final_url": "https://myklaticrete.com/",
        "page_title": "Homepage",
        "test_timestamp": "2026-10-15T01:00:00Z",
        "console_errors": [
            {
                "type": "error",
                "error_name": "ReferenceError",
                "message": "Uncaught ReferenceError: initAll is not defined",
                "locations": ["inline:56:57"],
                "confirmed": True,
            }
        ],
        "failed_requests": [],
    }

    norm = normalize_report(report_dict)
    registry = IssueRegistry()
    registry.process_normalized_report(norm)

    issues = registry.get_all_issues()
    assert len(issues) == 1
    issue_key = issues[0].issue_key

    # Explicitly resolve
    resolved = registry.resolve_issue(
        issue_key=issue_key,
        resolution_note="De-enqueued obsolete inline script binding initAll in functions.php",
        verifier="engineer_qa",
    )
    assert resolved.status == "resolved"
    assert "De-enqueued" in resolved.recommended_action
    assert resolved.last_verified_at != ""

    # Re-verify registry state
    updated_issue = registry.get_all_issues()[0]
    assert updated_issue.status == "resolved"


# ==============================================================================
# Scenario 14: Identical input evidence produces identical classifications
# ==============================================================================
def test_scenario_14_deterministic_reproducibility():
    """Classifying identical evidence repeatedly must yield identical categories, severities, priorities, and reasons."""
    for _ in range(5):
        fc1 = HealthClassifier.classify_failed_request(
            url="https://myklaticrete.com/rmkt/collect/18078917180/?random=12345",
            method="GET",
            http_status=404,
            error_text="Not Found",
            resource_type="image",
            is_main_document=False,
            tested_url="https://myklaticrete.com/",
        )
        fc2 = HealthClassifier.classify_failed_request(
            url="https://myklaticrete.com/rmkt/collect/18078917180/?random=99999",
            method="GET",
            http_status=404,
            error_text="Not Found",
            resource_type="image",
            is_main_document=False,
            tested_url="https://myklaticrete.com/",
        )
        assert fc1.category == fc2.category
        assert fc1.severity == fc2.severity
        assert fc1.confidence == fc2.confidence
        assert fc1.business_priority == fc2.business_priority
        assert fc1.classification_reason == fc2.classification_reason


# ==============================================================================
# Scenario 15: HTTP 200 returning an image where an HTML page is expected
# ==============================================================================
def test_scenario_15_http200_image_where_html_expected():
    """
    Distinguishes transport success from content delivery success:
    When an expected HTML category page returns HTTP 200 but serves an image (e.g. Tile-Adhesive.png),
    classifier must flag CORE_RELIABILITY (HIGH severity, P1 priority) and overall DEGRADED status.
    """
    fc = HealthClassifier.classify_document_delivery(
        tested_url="https://myklaticrete.com/product-category/tile-adhesive/",
        final_url="https://media.myklaticrete.com/mykl/2024/08/Tile-Adhesive.png",
        http_status=200,
        content_type="image/png",
        expected_page_type="category",
        redirect_chain=[
            {"url": "https://myklaticrete.com/product-category/tile-adhesive/", "status": 301},
            {"url": "https://media.myklaticrete.com/mykl/2024/08/Tile-Adhesive.png", "status": 200},
        ],
    )
    assert fc is not None
    assert fc.category == FindingCategory.CORE_RELIABILITY
    assert fc.severity == FindingSeverity.HIGH
    assert fc.business_priority == BusinessPriority.P1
    assert "unexpected content-type" in fc.classification_reason.lower()

    # Overall health must be DEGRADED, NOT HEALTHY!
    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc],
        page_title="Tile-Adhesive.png (294×229)",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.DEGRADED
    assert assessment.core_reliability.status == OverallHealthStatus.DEGRADED.value
    assert assessment.highest_priority == BusinessPriority.P1


# ==============================================================================
# Scenario 16: Redirect chain ending in a 404
# ==============================================================================
def test_scenario_16_redirect_chain_ending_in_404():
    """A redirect chain terminating in an HTTP 404 must be CORE_RELIABILITY, CRITICAL, P0."""
    fc = HealthClassifier.classify_document_delivery(
        tested_url="https://myklaticrete.com/old-dealer-path/",
        final_url="https://myklaticrete.com/locate-dealer/",
        http_status=404,
        content_type="text/html",
        expected_page_type="dealer_locator",
        redirect_chain=[
            {"url": "https://myklaticrete.com/old-dealer-path/", "status": 301},
            {"url": "https://myklaticrete.com/locate-dealer/", "status": 404},
        ],
    )
    assert fc is not None
    assert fc.category == FindingCategory.CORE_RELIABILITY
    assert fc.severity == FindingSeverity.CRITICAL
    assert fc.business_priority == BusinessPriority.P0
    assert "broken_redirect_chain" in fc.secondary_tags


# ==============================================================================
# Scenario 17: Redirect chain ending in a valid HTML page
# ==============================================================================
def test_scenario_17_redirect_chain_ending_in_valid_html():
    """A 301 redirect chain that resolves to an HTTP 200 HTML page is valid and must not trigger delivery mismatch."""
    fc = HealthClassifier.classify_document_delivery(
        tested_url="https://myklaticrete.com/product-category/tile-grout/",
        final_url="https://myklaticrete.com/products/application-tools/tile-grout-float/",
        http_status=200,
        content_type="text/html; charset=UTF-8",
        expected_page_type="category",
        redirect_chain=[
            {"url": "https://myklaticrete.com/product-category/tile-grout/", "status": 301},
            {"url": "https://myklaticrete.com/products/application-tools/tile-grout-float/", "status": 200},
        ],
    )
    assert fc is None  # Clean valid HTML delivery, no delivery mismatch finding

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[],
        page_title="Tile Grout Float",
        navigation_succeeded=True,
    )
    assert assessment.overall_status == OverallHealthStatus.HEALTHY
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value


# ==============================================================================
# Scenario 18: Consent-dependent tracking behavior
# ==============================================================================
def test_scenario_18_consent_dependent_tracking_behavior():
    """
    Consent-dependent telemetry failures (/ccm/collect) must state verification requirements
    without making unsubstantiated claims of business conversion loss.
    """
    fc = HealthClassifier.classify_failed_request(
        url="https://myklaticrete.com/ccm/collect",
        method="POST",
        http_status=None,
        error_text="net::ERR_BLOCKED_BY_CLIENT",
        resource_type="fetch",
        is_main_document=False,
        tested_url="https://myklaticrete.com/contact-us/",
    )
    assert fc.category == FindingCategory.MARKETING_MEASUREMENT
    assert fc.severity == FindingSeverity.MEDIUM
    assert "conversion loss" not in fc.business_impact.lower()
    assert "consent state synchronization" in fc.business_impact.lower()


# ==============================================================================
# Scenario 19: Failed collection endpoint with successful core page load
# ==============================================================================
def test_scenario_19_failed_collection_with_successful_core_load():
    """Multiple failed collection beacons (/ccm/collect and /rmkt/collect/) on an HTTP 200 page must remain HEALTHY_WITH_WARNINGS."""
    fc_rmkt = HealthClassifier.classify_failed_request(
        url="https://myklaticrete.com/rmkt/collect/18078917180/",
        method="POST",
        http_status=404,
        error_text="Not Found",
        resource_type="fetch",
        is_main_document=False,
        tested_url="https://myklaticrete.com/contact-us/",
    )
    fc_ccm = HealthClassifier.classify_failed_request(
        url="https://myklaticrete.com/ccm/collect",
        method="POST",
        http_status=404,
        error_text="Not Found",
        resource_type="fetch",
        is_main_document=False,
        tested_url="https://myklaticrete.com/contact-us/",
    )

    assessment = HealthClassifier.compute_overall_health(
        main_document_status=200,
        main_document_error=None,
        findings=[fc_rmkt, fc_ccm],
        page_title="Contact Us",
        navigation_succeeded=True,
    )
    # Must never be critical
    assert assessment.overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS
    assert assessment.core_reliability.status == OverallHealthStatus.HEALTHY.value
    assert assessment.marketing_measurement.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value


# ==============================================================================
# Scenario 20: Missing or unknown evidence yields unverified state
# ==============================================================================
def test_scenario_20_missing_or_unknown_evidence_yields_unverified():
    """An unclassified request without definitive telemetry must be assigned UNKNOWN category and OBSERVED/UNVERIFIED status."""
    fc = HealthClassifier.classify_failed_request(
        url="https://unknown-tracker.xyz/telemetry/event",
        method="GET",
        http_status=None,
        error_text="net::ERR_NAME_NOT_RESOLVED",
        resource_type="other",
        is_main_document=False,
        tested_url="https://myklaticrete.com/",
    )
    assert fc.category == FindingCategory.UNKNOWN
    assert fc.severity == FindingSeverity.LOW
    assert "requires verification" in fc.business_impact.lower()


# ==============================================================================
# Scenario 21: Reproducible core-document failure
# ==============================================================================
def test_scenario_21_reproducible_core_document_failure():
    """Multiple diagnostic runs observing a core 404 must accumulate occurrences and corroborate the failure."""
    report1 = {
        "test_run_id": "run_dealer_01",
        "tested_url": "https://myklaticrete.com/locate-dealer/",
        "final_url": "https://myklaticrete.com/locate-dealer/",
        "page_title": "Page not found - MYK Laticrete",
        "main_document_status": 404,
        "test_timestamp": "2026-10-15T01:00:00Z",
        "console_errors": [],
        "failed_requests": [
            {
                "url": "https://myklaticrete.com/locate-dealer/",
                "method": "GET",
                "http_status": 404,
                "error_text": "HTTP 404 Not Found",
                "resource_type": "document",
            }
        ],
    }

    report2 = {
        "test_run_id": "run_dealer_02",
        "tested_url": "https://myklaticrete.com/locate-dealer/",
        "final_url": "https://myklaticrete.com/locate-dealer/",
        "page_title": "Page not found - MYK Laticrete",
        "main_document_status": 404,
        "test_timestamp": "2026-10-15T02:00:00Z",
        "console_errors": [],
        "failed_requests": [
            {
                "url": "https://myklaticrete.com/locate-dealer/",
                "method": "GET",
                "http_status": 404,
                "error_text": "HTTP 404 Not Found",
                "resource_type": "document",
            }
        ],
    }

    norm1 = normalize_report(report1)
    norm2 = normalize_report(report2)

    assert norm1.health_assessment.overall_status == OverallHealthStatus.CRITICAL
    assert norm2.health_assessment.overall_status == OverallHealthStatus.CRITICAL

    registry = IssueRegistry()
    registry.process_normalized_report(norm1)
    registry.process_normalized_report(norm2)

    issues = registry.get_all_issues()
    core_issues = [i for i in issues if "404" in i.title or "locate-dealer" in i.title]
    assert len(core_issues) > 0
    assert core_issues[0].occurrence_count == 2
    assert core_issues[0].first_seen_at == "2026-10-15T01:00:00Z"
    assert core_issues[0].last_seen_at == "2026-10-15T02:00:00Z"

