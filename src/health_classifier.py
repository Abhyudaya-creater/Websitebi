"""
Evidence-Based Website Health Classification and Marketing Intelligence Engine.

Provides structured, deterministic, and explainable classification of browser
telemetry findings into distinct functional categories:
- CORE_RELIABILITY
- MARKETING_MEASUREMENT
- PERFORMANCE
- SEO
- ACCESSIBILITY
- SECURITY
- CONTENT_OR_CONFIGURATION
- UNKNOWN

Enforces the fundamental architectural rule:
Marketing measurement failures alone CANNOT trigger a CRITICAL overall website health status.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class FindingCategory(str, Enum):
    CORE_RELIABILITY = "CORE_RELIABILITY"
    MARKETING_MEASUREMENT = "MARKETING_MEASUREMENT"
    PERFORMANCE = "PERFORMANCE"
    SEO = "SEO"
    ACCESSIBILITY = "ACCESSIBILITY"
    SECURITY = "SECURITY"
    CONTENT_OR_CONFIGURATION = "CONTENT_OR_CONFIGURATION"
    UNKNOWN = "UNKNOWN"


class FindingSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class FindingConfidence(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class EvidenceStatus(str, Enum):
    OBSERVED = "OBSERVED"
    REPRODUCED = "REPRODUCED"
    CORROBORATED = "CORROBORATED"
    UNVERIFIED = "UNVERIFIED"


class OverallHealthStatus(str, Enum):
    CRITICAL = "CRITICAL"
    DEGRADED = "DEGRADED"
    HEALTHY_WITH_WARNINGS = "HEALTHY_WITH_WARNINGS"
    HEALTHY = "HEALTHY"
    UNKNOWN = "UNKNOWN"


class BusinessPriority(str, Enum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


# Patterns specifically identifying marketing measurement, analytics, and advertising telemetry
MARKETING_PATTERNS = [
    # Google Analytics & Tag Manager
    (re.compile(r"google-analytics\.com/(g/)?collect", re.IGNORECASE), "Google Analytics 4 collection endpoint"),
    (re.compile(r"analytics\.google\.com", re.IGNORECASE), "Google Analytics telemetry"),
    (re.compile(r"googletagmanager\.com/(gtm\.js|gtag/js)", re.IGNORECASE), "Google Tag Manager container script"),
    (re.compile(r"googleads\.g\.doubleclick\.net/pagead/viewthroughconversion", re.IGNORECASE), "Google Ads conversion tag"),
    (re.compile(r"/rmkt/collect(/|\?)?", re.IGNORECASE), "Google Ads remarketing collection endpoint"),
    (re.compile(r"/ccm/collect", re.IGNORECASE), "Cookie consent & compliance telemetry endpoint"),
    # Meta / Facebook Pixel
    (re.compile(r"connect\.facebook\.net/.+/fbevents\.js", re.IGNORECASE), "Meta Pixel core library script"),
    (re.compile(r"facebook\.com/tr(/|\?)", re.IGNORECASE), "Meta Pixel conversion beacon"),
    # Chatbot and Engagement Analytics
    (re.compile(r"cdn\.yellowmessenger\.com", re.IGNORECASE), "Yellow.ai chatbot analytics/widget script"),
    (re.compile(r"app\.yellow\.ai/api/blob-proxy", re.IGNORECASE), "Yellow.ai chatbot asset endpoint"),
    # Heatmaps & User Experience Telemetry
    (re.compile(r"clarity\.ms/collect", re.IGNORECASE), "Microsoft Clarity UX telemetry"),
    (re.compile(r"static\.hotjar\.com", re.IGNORECASE), "Hotjar analytics script"),
    (re.compile(r"linkedin\.com/px", re.IGNORECASE), "LinkedIn Insight Tag"),
]

# Static asset extensions
STATIC_ASSET_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico",
    ".woff", ".woff2", ".ttf", ".eot", ".css", ".mp4", ".webm",
}


@dataclass(frozen=True)
class FindingClassification:
    """Structured, evidence-backed classification for a single diagnostic finding."""
    category: FindingCategory
    severity: FindingSeverity
    confidence: FindingConfidence
    evidence_status: EvidenceStatus
    business_priority: BusinessPriority
    business_impact: str
    recommended_action: str
    classification_reason: str
    affected_url: str
    affected_resource: str
    http_status: Optional[int] = None
    secondary_tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category.value,
            "severity": self.severity.value,
            "confidence": self.confidence.value,
            "evidence_status": self.evidence_status.value,
            "business_priority": self.business_priority.value,
            "business_impact": self.business_impact,
            "recommended_action": self.recommended_action,
            "classification_reason": self.classification_reason,
            "affected_url": self.affected_url,
            "affected_resource": self.affected_resource,
            "http_status": self.http_status,
            "secondary_tags": self.secondary_tags,
        }


@dataclass(frozen=True)
class CategoryHealth:
    """Status assessment for a single functional category."""
    status: str  # HEALTHY, HEALTHY_WITH_WARNINGS, DEGRADED, CRITICAL, UNKNOWN
    issue_count: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    summary: str


@dataclass(frozen=True)
class OverallHealthAssessment:
    """Complete explainable website health determination."""
    overall_status: OverallHealthStatus
    core_reliability: CategoryHealth
    marketing_measurement: CategoryHealth
    performance: CategoryHealth
    seo: CategoryHealth
    accessibility: CategoryHealth
    highest_priority: BusinessPriority
    reasons: List[str]
    total_findings: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_status": self.overall_status.value,
            "highest_priority": self.highest_priority.value,
            "total_findings": self.total_findings,
            "reasons": self.reasons,
            "categories": {
                "core_reliability": self.core_reliability.__dict__,
                "marketing_measurement": self.marketing_measurement.__dict__,
                "performance": self.performance.__dict__,
                "seo": self.seo.__dict__,
                "accessibility": self.accessibility.__dict__,
            },
        }


class HealthClassifier:
    """
    Evidence-based classification engine for website health telemetry.
    """

    @staticmethod
    def is_marketing_endpoint(url: str) -> Tuple[bool, str]:
        """Check if request URL matches known analytics, tag management, or advertising patterns."""
        if not url:
            return False, ""
        for pattern, desc in MARKETING_PATTERNS:
            if pattern.search(url):
                return True, desc
        return False, ""

    @classmethod
    def classify_failed_request(
        cls,
        url: str,
        method: str = "GET",
        http_status: Optional[int] = None,
        error_text: str = "",
        resource_type: str = "other",
        is_main_document: bool = False,
        tested_url: str = "",
    ) -> FindingClassification:
        """
        Classify a failed HTTP request based on role, URL, status code, and impact.
        """
        parsed = urlparse(url)
        path = parsed.path
        is_marketing, mkt_desc = cls.is_marketing_endpoint(url)

        # 1. Main Document Failure -> CORE_RELIABILITY (CRITICAL / P0)
        if is_main_document or (tested_url and url.rstrip("/") == tested_url.rstrip("/")):
            if http_status and http_status >= 500:
                return FindingClassification(
                    category=FindingCategory.CORE_RELIABILITY,
                    severity=FindingSeverity.CRITICAL,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P0,
                    business_impact=f"Main website document failed to load with HTTP {http_status}. Visitors cannot access the page.",
                    recommended_action="Investigate origin server health, PHP/application error logs, or upstream proxy status immediately.",
                    classification_reason=f"Primary navigation request returned HTTP {http_status} server error.",
                    affected_url=tested_url or url,
                    affected_resource=url,
                    http_status=http_status,
                    secondary_tags=["server_error", "outage"],
                )
            if http_status and http_status == 404:
                return FindingClassification(
                    category=FindingCategory.CORE_RELIABILITY,
                    severity=FindingSeverity.CRITICAL,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P0,
                    business_impact=f"Main page URL returned HTTP 404 Not Found. Landing page is missing or misrouted.",
                    recommended_action="Verify web server routing rules, rewrite directives, and published permalink status.",
                    classification_reason="Target document returned HTTP 404 Not Found.",
                    affected_url=tested_url or url,
                    affected_resource=url,
                    http_status=http_status,
                    secondary_tags=["not_found", "routing"],
                )
            # Navigation timeout or connection failure on main document
            return FindingClassification(
                category=FindingCategory.CORE_RELIABILITY,
                severity=FindingSeverity.CRITICAL,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P0,
                business_impact=f"Main document connection failed ({error_text or 'Network error'}). Page is unreachable.",
                recommended_action="Check DNS resolution, TLS certificate validity, and edge CDN availability.",
                classification_reason=f"Main document navigation failed: {error_text}",
                affected_url=tested_url or url,
                affected_resource=url,
                http_status=http_status,
                secondary_tags=["connection_failure"],
            )

        # 2. Marketing Telemetry / Measurement Request Failure
        if is_marketing:
            # GTM loader failure is high severity (blocks all marketing measurement)
            if "gtm.js" in url or "gtag/js" in url:
                return FindingClassification(
                    category=FindingCategory.MARKETING_MEASUREMENT,
                    severity=FindingSeverity.HIGH,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P1,
                    business_impact="Google Tag Manager container script failed to load. All dependent analytics and advertising tags are uninitialized.",
                    recommended_action="Verify GTM container ID, publication status in Tag Manager console, and network firewall policies.",
                    classification_reason=f"Core tag container loader ({mkt_desc}) failed: {error_text or http_status}",
                    affected_url=tested_url or url,
                    affected_resource=url,
                    http_status=http_status,
                    secondary_tags=["tag_manager", "measurement_loader"],
                )

            # Collection endpoints (e.g. /ccm/collect, /rmkt/collect/, GA4 beacon)
            is_consent = "/ccm/collect" in url
            is_remarketing = "/rmkt/collect" in url or "googleads" in url
            is_ga4 = "google-analytics.com" in url or "analytics.google.com" in url

            if is_consent:
                impact = (
                    "Consent-management telemetry beacon (/ccm/collect) failed or returned an error. "
                    "Core page functionality remains intact. Consent state synchronization across external scripts requires verification."
                )
                action = "Check consent management platform (CMP) configuration, CDN proxy rules for /ccm/collect, and server response."
                reason = f"Cookie consent telemetry beacon (/ccm/collect) failed ({error_text or f'HTTP {http_status}'}). Core page accessible."
                priority = BusinessPriority.P2
                severity = FindingSeverity.MEDIUM
            elif is_remarketing:
                impact = (
                    "Observed failure or client-side abort on Google Ads remarketing collection request. "
                    "Core page navigation succeeded. In headless browser lab sessions, client-side blocking or missing "
                    "cookie consent frequently prevents beacon transmission without indicating production conversion loss."
                )
                action = "Inspect Google Ads remarketing tag trigger in GTM and verify endpoint is not blocked by ad blockers or WAF rules."
                reason = f"Advertising remarketing beacon ({mkt_desc}) failed ({error_text or f'HTTP {http_status}'}). Core page accessible."
                priority = BusinessPriority.P2
                severity = FindingSeverity.MEDIUM
            elif is_ga4:
                impact = (
                    "Google Analytics 4 collection request failed or timed out during lab test. "
                    "User session active, but single-hit event capture was not recorded in this session."
                )
                action = "Verify GA4 measurement ID, stream status, and ensure collection endpoint is uninhibited."
                reason = f"Google Analytics 4 collection request failed ({error_text or f'HTTP {http_status}'}). Core page accessible."
                priority = BusinessPriority.P2
                severity = FindingSeverity.MEDIUM
            else:
                impact = f"Third-party marketing telemetry ({mkt_desc}) failed to transmit. Auxiliary tracking may be missing."
                action = "Review marketing tag firing conditions and endpoint responsiveness."
                reason = f"Marketing measurement request ({mkt_desc}) failed with status {http_status or error_text or 'network error'}."
                priority = BusinessPriority.P3
                severity = FindingSeverity.LOW

            return FindingClassification(
                category=FindingCategory.MARKETING_MEASUREMENT,
                severity=severity,
                confidence=FindingConfidence.HIGH if http_status else FindingConfidence.MEDIUM,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=priority,
                business_impact=impact,
                recommended_action=action,
                classification_reason=reason,
                affected_url=tested_url or url,
                affected_resource=url,
                http_status=http_status,
                secondary_tags=["marketing_telemetry", "tracking"],
            )

        # 3. Static Asset or Non-Critical Subresource Failure
        is_static = any(path.lower().endswith(ext) for ext in STATIC_ASSET_EXTENSIONS)
        if is_static or resource_type in ("image", "font", "media"):
            if "favicon" in url.lower():
                return FindingClassification(
                    category=FindingCategory.CONTENT_OR_CONFIGURATION,
                    severity=FindingSeverity.INFO,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P3,
                    business_impact="Favicon icon request failed (HTTP 404). Visual brand indicator missing in browser tab; zero impact on page functionality.",
                    recommended_action="Place a valid favicon.ico in the document root or define explicit <link rel='icon'> tags.",
                    classification_reason="Favicon asset request failed with HTTP 404.",
                    affected_url=tested_url or url,
                    affected_resource=url,
                    http_status=http_status,
                    secondary_tags=["asset", "favicon"],
                )
            return FindingClassification(
                category=FindingCategory.CONTENT_OR_CONFIGURATION,
                severity=FindingSeverity.LOW,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P3,
                business_impact=f"Static asset ({path.split('/')[-1] or resource_type}) failed to load. Minor visual defect possible.",
                recommended_action="Verify asset path, CDN caching rules, and upload status in media library.",
                classification_reason=f"Static {resource_type} asset failed with HTTP {http_status or 'error'}.",
                affected_url=tested_url or url,
                affected_resource=url,
                http_status=http_status,
                secondary_tags=["static_asset"],
            )

        # 4. Unknown or Unverified Subresource
        severity = FindingSeverity.MEDIUM if (http_status and http_status >= 500) else FindingSeverity.LOW
        return FindingClassification(
            category=FindingCategory.UNKNOWN,
            severity=severity,
            confidence=FindingConfidence.MEDIUM,
            evidence_status=EvidenceStatus.OBSERVED,
            business_priority=BusinessPriority.P3,
            business_impact=f"Subresource request failed ({parsed.netloc}{path[:30]}). Direct business impact requires verification.",
            recommended_action="Review application network dependencies and server logs.",
            classification_reason=f"Unclassified request failed with HTTP {http_status or error_text}.",
            affected_url=tested_url or url,
            affected_resource=url,
            http_status=http_status,
            secondary_tags=["unclassified_network"],
        )

    @classmethod
    def classify_document_delivery(
        cls,
        tested_url: str,
        final_url: str,
        http_status: Optional[int],
        content_type: str = "",
        expected_page_type: str = "webpage",
        redirect_chain: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[FindingClassification]:
        """
        Evaluate whether the delivered document matches the intended page type.
        Distinguishes HTTP transport success (200 OK) from delivery of the intended HTML page.
        """
        if not final_url or not tested_url:
            return None

        ct_lower = (content_type or "").lower()
        final_path = urlparse(final_url).path.lower()
        is_media = ct_lower.startswith("image/") or any(final_path.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf"))
        expects_html = expected_page_type.lower() not in ("media", "image", "asset", "file")

        # 1. Expected HTML page redirected or resolved to raw media file
        if expects_html and is_media and final_url.rstrip("/") != tested_url.rstrip("/"):
            return FindingClassification(
                category=FindingCategory.CORE_RELIABILITY,
                severity=FindingSeverity.HIGH,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P1,
                business_impact=(
                    f"Expected HTML {expected_page_type} page redirected to a static media file ({final_url.split('/')[-1]}). "
                    "Visitors expecting an interactive product catalog or web content are presented with an isolated media asset without navigation."
                ),
                recommended_action="Update server redirect or rewrite rules to point the category URL to the active HTML landing page instead of the image attachment.",
                classification_reason=(
                    f"Transport succeeded (HTTP {http_status}), but delivered unexpected content-type '{content_type}' for expected {expected_page_type} page."
                ),
                affected_url=tested_url,
                affected_resource=final_url,
                http_status=http_status,
                secondary_tags=["misdirected_redirect", "unexpected_media_response"],
            )

        # 2. Redirect chain ending in 404
        if http_status == 404 and redirect_chain and len(redirect_chain) > 1:
            return FindingClassification(
                category=FindingCategory.CORE_RELIABILITY,
                severity=FindingSeverity.CRITICAL,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P0,
                business_impact=f"Redirect chain of {len(redirect_chain)} hops terminated in an HTTP 404 Not Found error.",
                recommended_action="Update the initial redirect destination to an active, valid landing page.",
                classification_reason=f"Redirect chain ended in HTTP 404 at {final_url}.",
                affected_url=tested_url,
                affected_resource=final_url,
                http_status=404,
                secondary_tags=["broken_redirect_chain"],
            )

        return None

    @classmethod
    def classify_console_error(
        cls,
        message: str,
        error_name: str = "Error",
        locations: Optional[List[str]] = None,
        root_cause_evidence: str = "",
        is_confirmed: bool = True,
        tested_url: str = "",
    ) -> FindingClassification:
        """
        Classify a browser console error based on stack trace, error message, and impact.
        """
        loc = locations[0] if locations else ""
        msg_lower = message.lower()

        # Check for known marketing or third-party widget errors
        is_mkt_script, mkt_desc = cls.is_marketing_endpoint(loc)
        if not is_mkt_script:
            is_mkt_script, mkt_desc = cls.is_marketing_endpoint(message)

        if is_mkt_script or "analytics" in msg_lower or "yellowmessenger" in msg_lower or "ym_warn" in msg_lower:
            return FindingClassification(
                category=FindingCategory.MARKETING_MEASUREMENT,
                severity=FindingSeverity.LOW,
                confidence=FindingConfidence.HIGH if is_confirmed else FindingConfidence.MEDIUM,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P3,
                business_impact=f"Client-side warning in third-party engagement script ({mkt_desc or 'analytics'}). User browsing continues uninhibited.",
                recommended_action="Inspect widget script configuration and parameter initialization.",
                classification_reason=f"Console error originated from marketing/engagement script: {loc or message[:50]}",
                affected_url=tested_url,
                affected_resource=loc or tested_url,
                secondary_tags=["console_warning", "third_party"],
            )

        # Application runtime script errors (e.g. initAll ReferenceError)
        if "referenceerror" in msg_lower or "syntaxerror" in msg_lower or "typeerror" in msg_lower:
            # Check if it affects an interactive component like phone input or forms
            is_form_component = "intl-tel-input" in msg_lower or "initall" in msg_lower or "wpcf7" in msg_lower
            if is_form_component:
                return FindingClassification(
                    category=FindingCategory.CORE_RELIABILITY,
                    severity=FindingSeverity.HIGH,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P1,
                    business_impact="JavaScript ReferenceError in contact/inquiry form script ('initAll is not defined'). May impair interactive form validation or phone input masking.",
                    recommended_action="Ensure 'intl-tel-input' library and 'initAll' callback function are loaded before calling script executes.",
                    classification_reason="Uncaught JavaScript exception in interactive form handler on page.",
                    affected_url=tested_url,
                    affected_resource=loc or tested_url,
                    secondary_tags=["javascript_runtime", "form_functionality"],
                )

            return FindingClassification(
                category=FindingCategory.CORE_RELIABILITY,
                severity=FindingSeverity.MEDIUM,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P2,
                business_impact=f"Uncaught JavaScript exception ({error_name}). Non-critical page interactions or event listeners may fail.",
                recommended_action="Debug script execution, verify variable declarations, and guard against undefined properties.",
                classification_reason=f"Uncaught browser exception: {message[:60]}",
                affected_url=tested_url,
                affected_resource=loc or tested_url,
                secondary_tags=["javascript_runtime"],
            )

        return FindingClassification(
            category=FindingCategory.CORE_RELIABILITY,
            severity=FindingSeverity.LOW,
            confidence=FindingConfidence.MEDIUM,
            evidence_status=EvidenceStatus.OBSERVED,
            business_priority=BusinessPriority.P3,
            business_impact="Browser console log/error recorded. No confirmed degradation of primary user journeys.",
            recommended_action="Review browser console output during page testing.",
            classification_reason=f"Browser console error: {message[:60]}",
            affected_url=tested_url,
            affected_resource=loc or tested_url,
            secondary_tags=["console_log"],
        )

    @classmethod
    def classify_performance(
        cls,
        metric_name: str,
        value_ms: Optional[float],
        resource_url: str = "",
        tested_url: str = "",
    ) -> Optional[FindingClassification]:
        """
        Classify performance metrics and bottlenecks against deterministic thresholds.
        """
        if value_ms is None:
            return None

        if metric_name == "time_to_first_byte_ttfb":
            if value_ms > 1500:
                return FindingClassification(
                    category=FindingCategory.PERFORMANCE,
                    severity=FindingSeverity.HIGH,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P1,
                    business_impact=f"High server response latency (TTFB {value_ms:.1f}ms exceeds 1500ms threshold). Initial render is delayed for all visitors.",
                    recommended_action="Audit origin database queries, enable PHP opcode caching, or investigate Sucuri CDN edge cache bypass.",
                    classification_reason=f"Observed TTFB {value_ms:.1f}ms exceeds high threshold of 1500ms.",
                    affected_url=tested_url,
                    affected_resource=tested_url,
                    secondary_tags=["ttfb", "server_latency"],
                )
            if value_ms > 800:
                return FindingClassification(
                    category=FindingCategory.PERFORMANCE,
                    severity=FindingSeverity.MEDIUM,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P2,
                    business_impact=f"Moderate server latency (TTFB {value_ms:.1f}ms exceeds recommended 800ms target).",
                    recommended_action="Optimize origin caching and verify edge cache HIT ratios.",
                    classification_reason=f"Observed TTFB {value_ms:.1f}ms exceeds 800ms target.",
                    affected_url=tested_url,
                    affected_resource=tested_url,
                    secondary_tags=["ttfb"],
                )

        if metric_name == "total_duration":
            if value_ms > 6000:
                return FindingClassification(
                    category=FindingCategory.PERFORMANCE,
                    severity=FindingSeverity.HIGH,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P1,
                    business_impact=f"Slow full page load duration ({value_ms/1000:.2f}s). High bounce risk on mobile devices.",
                    recommended_action="Defer non-critical third-party scripts, lazy-load off-screen assets, and optimize theme stylesheets.",
                    classification_reason=f"Total navigation load duration {value_ms:.1f}ms exceeded 6000ms threshold.",
                    affected_url=tested_url,
                    affected_resource=tested_url,
                    secondary_tags=["page_load_duration"],
                )
            if value_ms > 3500:
                return FindingClassification(
                    category=FindingCategory.PERFORMANCE,
                    severity=FindingSeverity.MEDIUM,
                    confidence=FindingConfidence.HIGH,
                    evidence_status=EvidenceStatus.OBSERVED,
                    business_priority=BusinessPriority.P2,
                    business_impact=f"Page load duration ({value_ms/1000:.2f}s) exceeds optimal 3.5s benchmark.",
                    recommended_action="Analyze network payload stats and optimize largest assets.",
                    classification_reason=f"Page load duration {value_ms:.1f}ms exceeded 3500ms benchmark.",
                    affected_url=tested_url,
                    affected_resource=tested_url,
                    secondary_tags=["page_load_duration"],
                )

        if metric_name == "slow_resource" and value_ms > 1200:
            return FindingClassification(
                category=FindingCategory.PERFORMANCE,
                severity=FindingSeverity.MEDIUM,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P2,
                business_impact=f"Third-party resource ({resource_url[:40]}) required {value_ms:.1f}ms to load, delaying thread completion.",
                recommended_action="Evaluate if resource can be asynchronously loaded, deferred, or self-hosted.",
                classification_reason=f"Resource latency {value_ms:.1f}ms exceeded 1200ms threshold.",
                affected_url=tested_url,
                affected_resource=resource_url,
                secondary_tags=["slow_resource"],
            )

        return None

    @classmethod
    def classify_seo(
        cls,
        issue_type: str,
        details: str = "",
        tested_url: str = "",
    ) -> FindingClassification:
        """
        Classify SEO metadata and crawlability findings.
        """
        if issue_type == "missing_title":
            return FindingClassification(
                category=FindingCategory.SEO,
                severity=FindingSeverity.HIGH,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P1,
                business_impact="Document <title> tag is missing or blank. Search crawlers cannot determine primary page subject.",
                recommended_action="Add an explicit, unique <title> tag matching page keyword strategy.",
                classification_reason="Document <title> element is missing or empty.",
                affected_url=tested_url,
                affected_resource=tested_url,
                secondary_tags=["title_tag", "crawlability"],
            )

        if issue_type == "missing_meta_description":
            return FindingClassification(
                category=FindingCategory.SEO,
                severity=FindingSeverity.LOW,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P2,
                business_impact="Meta description tag is absent. Search engines will auto-generate snippets, potentially reducing search click-through rate (CTR).",
                recommended_action="Configure a compelling 140-160 character meta description in SEO plugin/theme.",
                classification_reason="HTML head lacks meta[name='description'] tag.",
                affected_url=tested_url,
                affected_resource=tested_url,
                secondary_tags=["meta_description"],
            )

        if issue_type == "missing_h1":
            return FindingClassification(
                category=FindingCategory.SEO,
                severity=FindingSeverity.LOW,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P3,
                business_impact="Page lacks a top-level <h1> heading. Semantic hierarchy is incomplete for crawlers and screen readers.",
                recommended_action="Ensure exactly one descriptive <h1> element is present in main content area.",
                classification_reason="No <h1> element detected in page DOM.",
                affected_url=tested_url,
                affected_resource=tested_url,
                secondary_tags=["heading_hierarchy"],
            )

        return FindingClassification(
            category=FindingCategory.SEO,
            severity=FindingSeverity.LOW,
            confidence=FindingConfidence.MEDIUM,
            evidence_status=EvidenceStatus.OBSERVED,
            business_priority=BusinessPriority.P3,
            business_impact=f"Technical SEO observation: {details[:60]}",
            recommended_action="Inspect page source and verify search metadata guidelines.",
            classification_reason=f"SEO observation: {issue_type}",
            affected_url=tested_url,
            affected_resource=tested_url,
            secondary_tags=["seo_observation"],
        )

    @classmethod
    def classify_accessibility(
        cls,
        issue_type: str,
        count: int = 1,
        details: str = "",
        tested_url: str = "",
    ) -> FindingClassification:
        """
        Classify automated accessibility findings.
        """
        if issue_type == "missing_image_alt":
            return FindingClassification(
                category=FindingCategory.ACCESSIBILITY,
                severity=FindingSeverity.LOW,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P3,
                business_impact=f"{count} image(s) lack alternative text (alt attributes). Screen reader users cannot understand image content.",
                recommended_action="Provide concise, descriptive alt attributes for meaningful images and empty alt='' for decorative assets.",
                classification_reason=f"Detected {count} <img> element(s) missing alt attribute.",
                affected_url=tested_url,
                affected_resource=tested_url,
                secondary_tags=["image_alt", "wcag_1_1_1"],
            )

        if issue_type == "missing_form_labels":
            return FindingClassification(
                category=FindingCategory.ACCESSIBILITY,
                severity=FindingSeverity.MEDIUM,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P2,
                business_impact=f"{count} interactive form control(s) lack accessible labels (for/id or aria-label). Users with assistive technology cannot identify inputs.",
                recommended_action="Associate explicit <label for='...'> tags or provide descriptive aria-label attributes.",
                classification_reason=f"Detected {count} form control(s) lacking accessible names.",
                affected_url=tested_url,
                affected_resource=tested_url,
                secondary_tags=["form_labels", "wcag_3_3_2"],
            )

        if issue_type == "missing_html_lang":
            return FindingClassification(
                category=FindingCategory.ACCESSIBILITY,
                severity=FindingSeverity.LOW,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P3,
                business_impact="<html> element lacks a 'lang' attribute. Screen readers may mispronounce text.",
                recommended_action="Specify language on root element (e.g. <html lang='en-IN'>).",
                classification_reason="Document <html> element lacks lang attribute.",
                affected_url=tested_url,
                affected_resource=tested_url,
                secondary_tags=["html_lang", "wcag_3_1_1"],
            )

        if issue_type == "images_missing_dimensions":
            return FindingClassification(
                category=FindingCategory.ACCESSIBILITY,
                severity=FindingSeverity.LOW,
                confidence=FindingConfidence.HIGH,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P3,
                business_impact=f"{count} image(s) lack explicit width and height dimensions, causing cumulative layout shifts (CLS).",
                recommended_action="Add width and height attributes or CSS aspect-ratio to prevent unexpected visual jumps.",
                classification_reason=f"{count} image element(s) lack explicit dimensions.",
                affected_url=tested_url,
                affected_resource=tested_url,
                secondary_tags=["cls", "layout_shift"],
            )

        return FindingClassification(
            category=FindingCategory.ACCESSIBILITY,
            severity=FindingSeverity.LOW,
            confidence=FindingConfidence.MEDIUM,
            evidence_status=EvidenceStatus.OBSERVED,
            business_priority=BusinessPriority.P3,
            business_impact=f"Accessibility observation: {details[:60]}",
            recommended_action="Review automated accessibility scan findings against WCAG 2.1 AA.",
            classification_reason=f"Accessibility check: {issue_type}",
            affected_url=tested_url,
            affected_resource=tested_url,
            secondary_tags=["accessibility_scan"],
        )

    @classmethod
    def compute_category_health(
        cls,
        category: FindingCategory,
        findings: List[FindingClassification],
        default_healthy_summary: str = "Checks passed; no material issues detected.",
    ) -> CategoryHealth:
        """Summarize health for a single category."""
        cat_findings = [f for f in findings if f.category == category]
        crit_count = sum(1 for f in cat_findings if f.severity == FindingSeverity.CRITICAL)
        high_count = sum(1 for f in cat_findings if f.severity == FindingSeverity.HIGH)
        med_count = sum(1 for f in cat_findings if f.severity == FindingSeverity.MEDIUM)
        low_count = sum(1 for f in cat_findings if f.severity in (FindingSeverity.LOW, FindingSeverity.INFO))

        if crit_count > 0:
            status = OverallHealthStatus.CRITICAL.value
            summary = f"{crit_count} critical issue(s) confirmed in {category.value.lower().replace('_', ' ')}."
        elif high_count > 0:
            status = OverallHealthStatus.DEGRADED.value
            summary = f"{high_count} high-severity issue(s) observed in {category.value.lower().replace('_', ' ')}."
        elif med_count > 0 or low_count > 0:
            status = OverallHealthStatus.HEALTHY_WITH_WARNINGS.value
            summary = f"{len(cat_findings)} non-critical observation(s) recorded."
        else:
            status = OverallHealthStatus.HEALTHY.value
            summary = default_healthy_summary

        return CategoryHealth(
            status=status,
            issue_count=len(cat_findings),
            critical_count=crit_count,
            high_count=high_count,
            medium_count=med_count,
            low_count=low_count,
            summary=summary,
        )

    @classmethod
    def compute_overall_health(
        cls,
        main_document_status: Optional[int],
        main_document_error: Optional[str],
        findings: List[FindingClassification],
        page_title: str = "",
        navigation_succeeded: bool = True,
    ) -> OverallHealthAssessment:
        """
        Evaluate overall website health with explainability and strict safeguards:
        - Core reliability is evaluated independently from marketing measurement.
        - Marketing measurement issues CANNOT trigger CRITICAL overall health.
        - Overall health is explainable via specific finding reasons.
        """
        reasons: List[str] = []

        # 1. Evaluate Core Document & Navigation
        core_has_critical = False
        core_reasons = []

        if not navigation_succeeded or (main_document_status and main_document_status >= 500):
            core_has_critical = True
            core_reasons.append(
                f"Main navigation failed (HTTP {main_document_status or 'error'}: {main_document_error or 'unreachable'})."
            )
        elif main_document_status == 404:
            core_has_critical = True
            core_reasons.append("Main page returned HTTP 404 Not Found.")

        # Check for critical core findings
        core_crit_findings = [
            f for f in findings
            if f.category == FindingCategory.CORE_RELIABILITY and f.severity == FindingSeverity.CRITICAL
        ]
        if core_crit_findings:
            core_has_critical = True
            for f in core_crit_findings:
                core_reasons.append(f.classification_reason)

        # 2. Category-level Health Breakdown
        core_health = cls.compute_category_health(
            FindingCategory.CORE_RELIABILITY,
            findings,
            default_healthy_summary="Core page document loaded successfully (HTTP 200) and rendered.",
        )
        # Override core health status if main doc failed
        if core_has_critical:
            core_health = CategoryHealth(
                status=OverallHealthStatus.CRITICAL.value,
                issue_count=core_health.issue_count + 1,
                critical_count=core_health.critical_count + 1,
                high_count=core_health.high_count,
                medium_count=core_health.medium_count,
                low_count=core_health.low_count,
                summary=core_reasons[0] if core_reasons else "Critical core reliability failure.",
            )

        mkt_health = cls.compute_category_health(
            FindingCategory.MARKETING_MEASUREMENT,
            findings,
            default_healthy_summary="Marketing and analytics telemetry verified without failures.",
        )
        perf_health = cls.compute_category_health(
            FindingCategory.PERFORMANCE,
            findings,
            default_healthy_summary="Navigation timing and latencies within expected thresholds.",
        )
        seo_health = cls.compute_category_health(
            FindingCategory.SEO,
            findings,
            default_healthy_summary="Required indexability signals and metadata verified.",
        )
        a11y_health = cls.compute_category_health(
            FindingCategory.ACCESSIBILITY,
            findings,
            default_healthy_summary="Baseline accessibility checks passed.",
        )
        content_health = cls.compute_category_health(
            FindingCategory.CONTENT_OR_CONFIGURATION,
            findings,
            default_healthy_summary="Static assets and configurations verified.",
        )
        security_health = cls.compute_category_health(
            FindingCategory.SECURITY,
            findings,
            default_healthy_summary="Security configurations verified.",
        )

        # 3. Overall Status Determination
        if core_has_critical:
            overall_status = OverallHealthStatus.CRITICAL
            reasons.extend(core_reasons)
        elif core_health.status == OverallHealthStatus.DEGRADED.value:
            overall_status = OverallHealthStatus.DEGRADED
            reasons.append("Core functionality has high-severity impairment (e.g. fatal script in interactive journey).")
        elif mkt_health.status == OverallHealthStatus.DEGRADED.value:
            # GTM loader down or all analytics failing -> site is DEGRADED, but NOT CRITICAL
            overall_status = OverallHealthStatus.DEGRADED
            reasons.append("Core page is accessible, but primary marketing measurement suite (GTM/GA4) is non-functional.")
        elif any(
            h.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value
            for h in (core_health, mkt_health, perf_health, seo_health, a11y_health, content_health, security_health)
        ) or len(findings) > 0:
            overall_status = OverallHealthStatus.HEALTHY_WITH_WARNINGS
            warning_categories = []
            if mkt_health.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value:
                warning_categories.append(f"Marketing Measurement ({mkt_health.issue_count} issue)")
            if perf_health.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value:
                warning_categories.append(f"Performance ({perf_health.issue_count} issue)")
            if seo_health.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value:
                warning_categories.append(f"SEO ({seo_health.issue_count} issue)")
            if a11y_health.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value:
                warning_categories.append(f"Accessibility ({a11y_health.issue_count} issue)")
            if core_health.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value:
                warning_categories.append(f"Core Reliability ({core_health.issue_count} issue)")
            if content_health.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value:
                warning_categories.append(f"Content/Configuration ({content_health.issue_count} issue)")
            if security_health.status == OverallHealthStatus.HEALTHY_WITH_WARNINGS.value:
                warning_categories.append(f"Security ({security_health.issue_count} issue)")

            if not warning_categories and findings:
                warning_categories.append(f"Auxiliary Observations ({len(findings)} issue)")

            reasons.append(
                f"Core website is healthy and functional. Non-critical observations present in: {', '.join(warning_categories)}."
            )
        else:
            overall_status = OverallHealthStatus.HEALTHY
            reasons.append("All automated checks passed cleanly. Core pages, measurement, and metadata are healthy.")

        # 4. Highest Priority Derivation
        priorities = [f.business_priority for f in findings]
        if core_has_critical or BusinessPriority.P0 in priorities:
            highest_priority = BusinessPriority.P0
        elif BusinessPriority.P1 in priorities or overall_status == OverallHealthStatus.DEGRADED:
            highest_priority = BusinessPriority.P1
        elif BusinessPriority.P2 in priorities or overall_status == OverallHealthStatus.HEALTHY_WITH_WARNINGS:
            highest_priority = BusinessPriority.P2
        elif BusinessPriority.P3 in priorities:
            highest_priority = BusinessPriority.P3
        else:
            highest_priority = BusinessPriority.P3

        return OverallHealthAssessment(
            overall_status=overall_status,
            core_reliability=core_health,
            marketing_measurement=mkt_health,
            performance=perf_health,
            seo=seo_health,
            accessibility=a11y_health,
            highest_priority=highest_priority,
            reasons=reasons,
            total_findings=len(findings),
        )
