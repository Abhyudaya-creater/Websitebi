"""
Normalize diagnostic report data for the Klaticrete Live Website BI pipeline.

Validates incoming reports against JSON schema, normalizes timestamps to UTC,
redacts sensitive data, generates deterministic issue keys, and extracts
structured TestRun and Finding records.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import jsonschema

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

logger = logging.getLogger(__name__)

# Default path to JSON schema
DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "diagnostic-report.schema.json"

# Redaction patterns for secrets, credentials, tokens, and authorization headers
SECRET_PATTERNS = [
    (re.compile(r"(?i)\b(bearer\s+)[a-zA-Z0-9\-\._~\+\/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(basic\s+)[a-zA-Z0-9\+\/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(?i)(cookie|set-cookie)\s*:\s*([^\r\n;]+)", re.IGNORECASE), r"\1: [REDACTED]"),
    (re.compile(r'(?i)"(password|passwd|secret|api_key|apikey|token|access_token|auth_token)"\s*:\s*"[^"]*"'), r'"\1": "[REDACTED]"'),
    (re.compile(r"(?i)\b(aws4-hmac-sha256&x-amz-credential=)[^&\s]+", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(x-amz-signature=)[^&\s]+", re.IGNORECASE), r"\1[REDACTED]"),
]


@dataclass(frozen=True)
class TestRunRecord:
    """Row record corresponding to the Test_Runs Google Sheets tab."""
    test_run_id: str
    test_timestamp: str  # ISO 8601 UTC
    tested_url: str
    final_url: str
    page_title: str
    browser_version: str
    viewport_width: Optional[int]
    viewport_height: Optional[int]
    device_profile: str
    run_status: str
    duration_ms: Optional[float]
    console_error_count: int
    failed_request_count: int
    report_version: str

    def to_row(self) -> List[Any]:
        return [
            self.test_run_id,
            self.test_timestamp,
            self.tested_url,
            self.final_url,
            self.page_title,
            self.browser_version,
            self.viewport_width if self.viewport_width is not None else "",
            self.viewport_height if self.viewport_height is not None else "",
            self.device_profile,
            self.run_status,
            self.duration_ms if self.duration_ms is not None else "",
            self.console_error_count,
            self.failed_request_count,
            self.report_version,
        ]


@dataclass(frozen=True)
class FindingRecord:
    """Row record corresponding to the Findings Google Sheets tab."""
    finding_id: str
    test_run_id: str
    issue_key: str
    detected_at: str  # ISO 8601 UTC
    url: str
    category: str
    severity: str
    title: str
    description: str
    evidence: str
    resource_url: str
    http_status: str
    confidence: str
    suggested_action: str
    source_tool: str
    # Phase 3 Evidence-Based Classification extensions (backward-compatible defaults)
    primary_category: str = "UNKNOWN"
    evidence_status: str = "OBSERVED"
    business_impact: str = ""
    recommended_action: str = ""
    classification_reason: str = ""
    business_priority: str = "P3"
    classification: Optional[FindingClassification] = None

    def to_row(self) -> List[Any]:
        return [
            self.finding_id,
            self.test_run_id,
            self.issue_key,
            self.detected_at,
            self.url,
            self.category,
            self.severity,
            self.title,
            self.description,
            self.evidence,
            self.resource_url,
            self.http_status,
            self.confidence,
            self.suggested_action,
            self.source_tool,
        ]


@dataclass
class NormalizedReport:
    """Complete normalized diagnostic payload ready for ingestion."""
    test_run: TestRunRecord
    findings: List[FindingRecord] = field(default_factory=list)
    provenance: Dict[str, Any] = field(default_factory=dict)
    health_assessment: Optional[OverallHealthAssessment] = None


def load_schema(schema_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load JSON Schema definition from disk."""
    path = schema_path or DEFAULT_SCHEMA_PATH
    if not path.is_file():
        raise FileNotFoundError(f"Schema not found at {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_report(report_dict: Dict[str, Any], schema_path: Optional[Path] = None) -> None:
    """Validate report dictionary against the JSON schema."""
    schema = load_schema(schema_path)
    jsonschema.validate(instance=report_dict, schema=schema)


def normalize_timestamp(timestamp_str: str) -> Tuple[str, str]:
    """
    Parse a timestamp string and return:
      (utc_iso_8601_string, original_provenance_info)
    """
    if not timestamp_str or not isinstance(timestamp_str, str):
        now = datetime.now(timezone.utc)
        return now.strftime("%Y-%m-%dT%H:%M:%SZ"), "missing_or_invalid"

    raw = timestamp_str.strip()
    try:
        # Standard fromisoformat handles +05:30, Z, and offsets
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            # If naive, assume UTC but flag in provenance
            dt = dt.replace(tzinfo=timezone.utc)
            orig_tz = "assumed_utc"
        else:
            orig_tz = str(dt.tzinfo)

        utc_dt = dt.astimezone(timezone.utc)
        utc_iso = utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        return utc_iso, f"original='{raw}', tz='{orig_tz}'"
    except Exception as exc:
        logger.warning(f"Failed to parse timestamp '{timestamp_str}': {exc}. Defaulting to UTC now.")
        now = datetime.now(timezone.utc)
        return now.strftime("%Y-%m-%dT%H:%M:%SZ"), f"parse_error: {exc}"


def redact_sensitive_data(text: str) -> str:
    """
    Redact secrets, authorization headers, credentials, and sensitive query params.
    """
    if not text or not isinstance(text, str):
        return ""

    sanitized = text
    # Apply regex redactions
    for pattern, replacement in SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)

    # Redact known sensitive query params in URLs embedded in text
    def sanitize_url(match: re.Match) -> str:
        url = match.group(0)
        try:
            parsed = urlparse(url)
            if not parsed.query:
                return url
            query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
            new_pairs = []
            sensitive_keys = {
                "password", "pwd", "token", "access_token", "auth_token",
                "api_key", "apikey", "secret", "cvv", "creditcard", "x-amz-signature"
            }
            for k, v in query_pairs:
                if k.lower() in sensitive_keys:
                    new_pairs.append((k, "[REDACTED]"))
                else:
                    new_pairs.append((k, v))
            return urlunparse(parsed._replace(query=urlencode(new_pairs)))
        except Exception:
            return url

    url_regex = re.compile(r"https?://[^\s<>\"']+")
    sanitized = url_regex.sub(sanitize_url, sanitized)
    return sanitized


def generate_issue_key(category: str, signature_parts: List[str]) -> str:
    """
    Generate a deterministic issue key: ISSUE-<CATEGORY>-<8_HEX_CHARS>.
    Normalizes signature components to avoid duplicate keys for the same root cause.
    """
    clean_parts = []
    for part in signature_parts:
        if not part:
            continue
        p = str(part).strip()
        # Strip transient line numbers and volatile query parameters
        p = re.sub(r":\d+(:\d+)?", "", p)
        p = re.sub(r"\?[a-zA-Z0-9_\-=&%]+", "", p)
        # Strip memory addresses like 0x123abc or VM\d+
        p = re.sub(r"VM\d+", "VM", p)
        clean_parts.append(p.lower())

    normalized_signature = "::".join(clean_parts)
    hash_digest = hashlib.sha256(normalized_signature.encode("utf-8")).hexdigest()[:8].upper()
    cat_prefix = category.upper()[:4]
    return f"ISSUE-{cat_prefix}-{hash_digest}"


def generate_finding_id(test_run_id: str, issue_key: str, index: int) -> str:
    """Deterministic, unique finding identifier."""
    raw = f"{test_run_id}:{issue_key}:{index}"
    h = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8].upper()
    return f"FINDING-{h}"


def extract_browser_version(user_agent: str) -> str:
    """Extract browser and version from User-Agent string."""
    if not user_agent:
        return "Unknown"
    match = re.search(r"Chrome/([\d\.]+)", user_agent)
    if match:
        return f"Chrome/{match.group(1)}"
    match = re.search(r"Firefox/([\d\.]+)", user_agent)
    if match:
        return f"Firefox/{match.group(1)}"
    match = re.search(r"Version/([\d\.]+).*Safari", user_agent)
    if match:
        return f"Safari/{match.group(1)}"
    return user_agent[:30]


def normalize_report(report_dict: Dict[str, Any], schema_path: Optional[Path] = None) -> NormalizedReport:
    """
    Validate, sanitize, and transform raw diagnostic report into TestRunRecord and FindingRecords.
    """
    validate_report(report_dict, schema_path)

    test_run_id = report_dict["test_run_id"]
    tested_url = report_dict.get("tested_url", "")
    final_url = report_dict.get("final_url", tested_url)
    page_title = report_dict.get("page_title", "")
    raw_timestamp = report_dict.get("test_timestamp", "")
    report_version = report_dict.get("schema_version", "1.0.0")

    utc_timestamp, orig_provenance = normalize_timestamp(raw_timestamp)

    env = report_dict.get("environment") or {}
    user_agent = env.get("user_agent", "")
    browser_version = extract_browser_version(user_agent)

    viewport = env.get("viewport") or {}
    viewport_width = viewport.get("width")
    viewport_height = viewport.get("height")
    device_profile = env.get("device_profile") or ("mobile" if (viewport_width and viewport_width < 600) else "desktop")

    perf = report_dict.get("performance_findings") or {}
    nav_timing = perf.get("navigation_timing_ms") or {}
    duration_ms = nav_timing.get("total_duration")

    console_errors = report_dict.get("console_errors") or []
    failed_requests = report_dict.get("failed_requests") or []

    run_status = "SUCCESS"

    test_run = TestRunRecord(
        test_run_id=test_run_id,
        test_timestamp=utc_timestamp,
        tested_url=tested_url,
        final_url=final_url,
        page_title=page_title,
        browser_version=browser_version,
        viewport_width=int(viewport_width) if viewport_width is not None else None,
        viewport_height=int(viewport_height) if viewport_height is not None else None,
        device_profile=device_profile,
        run_status=run_status,
        duration_ms=float(duration_ms) if duration_ms is not None else None,
        console_error_count=len(console_errors),
        failed_request_count=len(failed_requests),
        report_version=report_version,
    )

    findings: List[FindingRecord] = []
    finding_counter = 0

    # 1. Process Console Errors
    for err in console_errors:
        finding_counter += 1
        msg = err.get("message", "")
        err_name = err.get("error_name") or "Error"
        locations = err.get("locations") or []
        evidence = err.get("root_cause_evidence") or "; ".join(locations) or msg
        is_confirmed = err.get("confirmed", True)

        issue_key = generate_issue_key("javascript", [err_name, msg])
        finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)

        fc = HealthClassifier.classify_console_error(
            message=msg,
            error_name=err_name,
            locations=locations,
            root_cause_evidence=evidence,
            is_confirmed=is_confirmed,
            tested_url=final_url,
        )

        findings.append(
            FindingRecord(
                finding_id=finding_id,
                test_run_id=test_run_id,
                issue_key=issue_key,
                detected_at=utc_timestamp,
                url=final_url,
                category="javascript",
                severity=fc.severity.value.lower(),
                title=redact_sensitive_data(f"Console {err_name}: {msg.splitlines()[0][:80]}"),
                description=redact_sensitive_data(msg),
                evidence=redact_sensitive_data(evidence),
                resource_url=locations[0] if locations else final_url,
                http_status="",
                confidence="confirmed" if is_confirmed else "suspected",
                suggested_action=fc.recommended_action,
                source_tool="chrome-devtools-mcp:console",
                primary_category=fc.category.value,
                evidence_status=fc.evidence_status.value,
                business_impact=fc.business_impact,
                recommended_action=fc.recommended_action,
                classification_reason=fc.classification_reason,
                business_priority=fc.business_priority.value,
                classification=fc,
            )
        )

    # 2. Process Failed Requests
    for req in failed_requests:
        finding_counter += 1
        req_url = req.get("url", "")
        status_code = req.get("http_status")
        method = req.get("method", "GET")
        error_text = req.get("error_text", "")
        parsed = urlparse(req_url)

        issue_key = generate_issue_key("network", [method, parsed.netloc, parsed.path, str(status_code)])
        finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)

        fc = HealthClassifier.classify_failed_request(
            url=req_url,
            method=method,
            http_status=status_code,
            error_text=error_text,
            resource_type=req.get("resource_type", "other"),
            is_main_document=(req_url.rstrip("/") == tested_url.rstrip("/")),
            tested_url=final_url,
        )

        title = f"HTTP {status_code} on {method} {parsed.path[:40]}" if status_code else f"Network failure on {method} {parsed.path[:40]}"

        findings.append(
            FindingRecord(
                finding_id=finding_id,
                test_run_id=test_run_id,
                issue_key=issue_key,
                detected_at=utc_timestamp,
                url=final_url,
                category="network",
                severity=fc.severity.value.lower(),
                title=redact_sensitive_data(title),
                description=redact_sensitive_data(error_text or f"Request to {req_url} failed with status {status_code}"),
                evidence=redact_sensitive_data(f"Method={method}, Status={status_code}, URL={req_url}"),
                resource_url=redact_sensitive_data(req_url),
                http_status=str(status_code) if status_code is not None else "",
                confidence="confirmed",
                suggested_action=fc.recommended_action,
                source_tool="chrome-devtools-mcp:network",
                primary_category=fc.category.value,
                evidence_status=fc.evidence_status.value,
                business_impact=fc.business_impact,
                recommended_action=fc.recommended_action,
                classification_reason=fc.classification_reason,
                business_priority=fc.business_priority.value,
                classification=fc,
            )
        )

    # 3. Process Console Warnings & DOM Issues (Selective)
    warnings = report_dict.get("console_warnings_and_issues") or []
    for w in warnings:
        w_type = w.get("type", "warn")
        code = w.get("code") or ""
        msg = w.get("message") or w.get("description") or ""

        # Only register meaningful actionable DOM / script issues
        if "dimensions" in msg.lower() or code == "LazyLoadedImagesMissingDimensions":
            finding_counter += 1
            issue_key = generate_issue_key("dom", ["LazyLoadedImagesMissingDimensions"])
            finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)
            img_count = w.get("count", 1)
            fc = HealthClassifier.classify_accessibility("images_missing_dimensions", count=img_count, tested_url=final_url)
            findings.append(
                FindingRecord(
                    finding_id=finding_id,
                    test_run_id=test_run_id,
                    issue_key=issue_key,
                    detected_at=utc_timestamp,
                    url=final_url,
                    category="dom",
                    severity=fc.severity.value.lower(),
                    title="Lazy-loaded images missing explicit width/height dimensions",
                    description=redact_sensitive_data(msg),
                    evidence=redact_sensitive_data(f"Reported issue count: {img_count}"),
                    resource_url=final_url,
                    http_status="",
                    confidence="observation",
                    suggested_action=fc.recommended_action,
                    source_tool="chrome-devtools-mcp:console",
                    primary_category=fc.category.value,
                    evidence_status=fc.evidence_status.value,
                    business_impact=fc.business_impact,
                    recommended_action=fc.recommended_action,
                    classification_reason=fc.classification_reason,
                    business_priority=fc.business_priority.value,
                    classification=fc,
                )
            )

    # 4. Process Critical Performance & Lighthouse Audit Failures (Filtering non-defects)
    perf_bottlenecks = perf.get("key_performance_bottlenecks") or []
    for pb in perf_bottlenecks:
        finding_counter += 1
        issue_name = pb.get("issue", "PerformanceBottleneck")
        resource = pb.get("resource", "")
        duration = pb.get("observed_duration_ms")
        evidence = pb.get("finding") or f"Resource {resource} took {duration}ms"

        issue_key = generate_issue_key("performance", [issue_name, resource])
        finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)
        fc = HealthClassifier.classify_performance(
            metric_name="slow_resource",
            value_ms=duration,
            resource_url=resource,
            tested_url=final_url,
        ) or FindingClassification(
            category=FindingCategory.PERFORMANCE,
            severity=FindingSeverity.MEDIUM if (duration and duration > 1000) else FindingSeverity.LOW,
            confidence=FindingConfidence.MEDIUM,
            evidence_status=EvidenceStatus.OBSERVED,
            business_priority=BusinessPriority.P2,
            business_impact=f"Resource latency impacted initial rendering: {duration}ms" if duration else issue_name,
            recommended_action="Optimize resource delivery, enable compression, or defer execution.",
            classification_reason=f"Performance bottleneck: {issue_name}",
            affected_url=final_url,
            affected_resource=resource,
        )

        findings.append(
            FindingRecord(
                finding_id=finding_id,
                test_run_id=test_run_id,
                issue_key=issue_key,
                detected_at=utc_timestamp,
                url=final_url,
                category="performance",
                severity=fc.severity.value.lower(),
                title=f"Performance: {issue_name[:60]}",
                description=f"Resource latency impacted initial rendering: {duration}ms" if duration else issue_name,
                evidence=redact_sensitive_data(evidence),
                resource_url=redact_sensitive_data(resource),
                http_status="",
                confidence="observation",
                suggested_action=fc.recommended_action,
                source_tool="chrome-devtools-mcp:performance",
                primary_category=fc.category.value,
                evidence_status=fc.evidence_status.value,
                business_impact=fc.business_impact,
                recommended_action=fc.recommended_action,
                classification_reason=fc.classification_reason,
                business_priority=fc.business_priority.value,
                classification=fc,
            )
        )

    # Selectively process Lighthouse audit failures - DO NOT classify all audit failures as defects
    actionable_audits = {
        "meta-viewport": {
            "severity": "medium",
            "category": "seo",
            "primary_category": FindingCategory.SEO,
            "action": "Remove user-scalable=no from meta viewport to comply with accessibility & mobile SEO.",
            "confidence": "confirmed",
        },
        "crawlable-anchors": {
            "severity": "medium",
            "category": "seo",
            "primary_category": FindingCategory.SEO,
            "action": "Ensure all navigation links provide valid href attributes.",
            "confidence": "observation",
        },
        "aria-hidden-focus": {
            "severity": "low",
            "category": "accessibility",
            "primary_category": FindingCategory.ACCESSIBILITY,
            "action": "Remove focusable descendants from [aria-hidden='true'] elements.",
            "confidence": "observation",
        },
    }

    lh_failures = perf.get("lighthouse_audit_failures") or []
    for lhf in lh_failures:
        audit_id = lhf.get("audit", "")
        if audit_id in actionable_audits:
            finding_counter += 1
            meta = actionable_audits[audit_id]
            issue_key = generate_issue_key(meta["category"], [audit_id])
            finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)

            fc = FindingClassification(
                category=meta["primary_category"],
                severity=FindingSeverity(meta["severity"].upper()),
                confidence=FindingConfidence.HIGH if meta["confidence"] == "confirmed" else FindingConfidence.MEDIUM,
                evidence_status=EvidenceStatus.OBSERVED,
                business_priority=BusinessPriority.P2 if meta["severity"] == "medium" else BusinessPriority.P3,
                business_impact=f"Lighthouse audit '{audit_id}' failed: {lhf.get('evidence', '')[:80]}",
                recommended_action=meta["action"],
                classification_reason=f"Lighthouse automated audit failure: {audit_id}",
                affected_url=final_url,
                affected_resource=final_url,
            )

            findings.append(
                FindingRecord(
                    finding_id=finding_id,
                    test_run_id=test_run_id,
                    issue_key=issue_key,
                    detected_at=utc_timestamp,
                    url=final_url,
                    category=meta["category"],
                    severity=meta["severity"],
                    title=f"Lighthouse {audit_id}: {lhf.get('evidence', '')[:60]}",
                    description=lhf.get("evidence", ""),
                    evidence=redact_sensitive_data(lhf.get("evidence", "")),
                    resource_url=final_url,
                    http_status="",
                    confidence=meta["confidence"],
                    suggested_action=meta["action"],
                    source_tool="chrome-devtools-mcp:lighthouse",
                    primary_category=fc.category.value,
                    evidence_status=fc.evidence_status.value,
                    business_impact=fc.business_impact,
                    recommended_action=fc.recommended_action,
                    classification_reason=fc.classification_reason,
                    business_priority=fc.business_priority.value,
                    classification=fc,
                )
            )

    # 5. Process Ingested SEO & Accessibility Signals (if present)
    seo_signals = report_dict.get("seo_signals") or {}
    if seo_signals:
        if seo_signals.get("meta_description") == "":
            finding_counter += 1
            fc_seo = HealthClassifier.classify_seo("missing_meta_description", tested_url=final_url)
            issue_key = generate_issue_key("seo", ["missing_meta_description"])
            finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)
            findings.append(
                FindingRecord(
                    finding_id=finding_id,
                    test_run_id=test_run_id,
                    issue_key=issue_key,
                    detected_at=utc_timestamp,
                    url=final_url,
                    category="seo",
                    severity=fc_seo.severity.value.lower(),
                    title="Missing Meta Description Tag",
                    description=fc_seo.business_impact,
                    evidence="Document <head> lacks meta[name='description'] tag",
                    resource_url=final_url,
                    http_status="",
                    confidence="confirmed",
                    suggested_action=fc_seo.recommended_action,
                    source_tool="chrome-devtools-mcp:dom",
                    primary_category=fc_seo.category.value,
                    evidence_status=fc_seo.evidence_status.value,
                    business_impact=fc_seo.business_impact,
                    recommended_action=fc_seo.recommended_action,
                    classification_reason=fc_seo.classification_reason,
                    business_priority=fc_seo.business_priority.value,
                    classification=fc_seo,
                )
            )

        if seo_signals.get("h1_count", 1) == 0:
            finding_counter += 1
            fc_h1 = HealthClassifier.classify_seo("missing_h1", tested_url=final_url)
            issue_key = generate_issue_key("seo", ["missing_h1"])
            finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)
            findings.append(
                FindingRecord(
                    finding_id=finding_id,
                    test_run_id=test_run_id,
                    issue_key=issue_key,
                    detected_at=utc_timestamp,
                    url=final_url,
                    category="seo",
                    severity=fc_h1.severity.value.lower(),
                    title="Missing <h1> Top-Level Heading",
                    description=fc_h1.business_impact,
                    evidence="No <h1> element found in DOM",
                    resource_url=final_url,
                    http_status="",
                    confidence="confirmed",
                    suggested_action=fc_h1.recommended_action,
                    source_tool="chrome-devtools-mcp:dom",
                    primary_category=fc_h1.category.value,
                    evidence_status=fc_h1.evidence_status.value,
                    business_impact=fc_h1.business_impact,
                    recommended_action=fc_h1.recommended_action,
                    classification_reason=fc_h1.classification_reason,
                    business_priority=fc_h1.business_priority.value,
                    classification=fc_h1,
                )
            )

    a11y_signals = report_dict.get("accessibility_signals") or {}
    if a11y_signals:
        unalt_imgs = a11y_signals.get("images_without_alt", 0)
        if unalt_imgs > 0:
            finding_counter += 1
            fc_alt = HealthClassifier.classify_accessibility("missing_image_alt", count=unalt_imgs, tested_url=final_url)
            issue_key = generate_issue_key("accessibility", ["missing_image_alt"])
            finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)
            findings.append(
                FindingRecord(
                    finding_id=finding_id,
                    test_run_id=test_run_id,
                    issue_key=issue_key,
                    detected_at=utc_timestamp,
                    url=final_url,
                    category="accessibility",
                    severity=fc_alt.severity.value.lower(),
                    title=f"{unalt_imgs} Image(s) Missing Alt Attributes",
                    description=fc_alt.business_impact,
                    evidence=f"Observed {unalt_imgs} <img> elements without alt attribute",
                    resource_url=final_url,
                    http_status="",
                    confidence="confirmed",
                    suggested_action=fc_alt.recommended_action,
                    source_tool="chrome-devtools-mcp:dom",
                    primary_category=fc_alt.category.value,
                    evidence_status=fc_alt.evidence_status.value,
                    business_impact=fc_alt.business_impact,
                    recommended_action=fc_alt.recommended_action,
                    classification_reason=fc_alt.classification_reason,
                    business_priority=fc_alt.business_priority.value,
                    classification=fc_alt,
                )
            )

    # 5b. Process Document Delivery and Content-Type Verification
    doc_content_type = report_dict.get("main_document_content_type") or ""
    redirect_chain = report_dict.get("redirect_chain") or []
    expected_page_type = report_dict.get("page_type") or "webpage"

    fc_delivery = HealthClassifier.classify_document_delivery(
        tested_url=tested_url,
        final_url=final_url,
        http_status=report_dict.get("main_document_status") or 200,
        content_type=doc_content_type,
        expected_page_type=expected_page_type,
        redirect_chain=redirect_chain,
    )
    if fc_delivery:
        finding_counter += 1
        issue_key = generate_issue_key("core", [fc_delivery.secondary_tags[0] if fc_delivery.secondary_tags else "document_delivery"])
        finding_id = generate_finding_id(test_run_id, issue_key, finding_counter)
        findings.append(
            FindingRecord(
                finding_id=finding_id,
                test_run_id=test_run_id,
                issue_key=issue_key,
                detected_at=utc_timestamp,
                url=final_url,
                category="network",
                severity=fc_delivery.severity.value.lower(),
                title=f"Delivery Mismatch: {fc_delivery.classification_reason[:60]}",
                description=fc_delivery.business_impact,
                evidence=f"Tested={tested_url}, Final={final_url}, Content-Type={doc_content_type}",
                resource_url=final_url,
                http_status=str(fc_delivery.http_status) if fc_delivery.http_status else "",
                confidence="confirmed",
                suggested_action=fc_delivery.recommended_action,
                source_tool="chrome-devtools-mcp:navigation",
                primary_category=fc_delivery.category.value,
                evidence_status=fc_delivery.evidence_status.value,
                business_impact=fc_delivery.business_impact,
                recommended_action=fc_delivery.recommended_action,
                classification_reason=fc_delivery.classification_reason,
                business_priority=fc_delivery.business_priority.value,
                classification=fc_delivery,
            )
        )

    # 6. Compute Overall Website Health Assessment
    main_doc_status = report_dict.get("main_document_status")
    nav_error = report_dict.get("navigation_error")
    classified_objs = [f.classification for f in findings if f.classification is not None]

    overall_health = HealthClassifier.compute_overall_health(
        main_document_status=main_doc_status,
        main_document_error=nav_error,
        findings=classified_objs,
        page_title=page_title,
        navigation_succeeded=(nav_error is None and (main_doc_status is None or main_doc_status < 400)),
    )

    provenance = {
        "source_report_id": test_run_id,
        "normalized_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timestamp_provenance": orig_provenance,
        "raw_limitations": report_dict.get("limitations", []),
        "health_assessment": overall_health.to_dict(),
    }

    return NormalizedReport(
        test_run=test_run,
        findings=findings,
        provenance=provenance,
        health_assessment=overall_health,
    )
