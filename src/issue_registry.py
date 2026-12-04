"""
Issue Registry and URL Inventory manager for the Klaticrete Live Website BI pipeline.

Enforces issue lifecycle policies:
- Deterministic key matching
- Occurrence counting
- First-seen / last-seen timeline tracking
- Never resolving an issue purely due to absence in a subsequent run
- Explicit resolution & verified retesting
- Affected URL tracking
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from src.normalize_report import FindingRecord, NormalizedReport

logger = logging.getLogger(__name__)


@dataclass
class IssueRecord:
    """Row record corresponding to the Issue_Register Google Sheets tab."""
    issue_key: str
    title: str
    category: str
    severity: str
    first_seen_at: str  # ISO 8601 UTC
    last_seen_at: str   # ISO 8601 UTC
    occurrence_count: int
    affected_urls: str  # Comma-separated unique URLs
    status: str         # open, in_progress, resolved, reopened, wont_fix
    owner: str          # default "unassigned"
    recommended_action: str
    last_verified_at: str = ""  # ISO 8601 UTC or empty

    def to_row(self) -> List[Any]:
        return [
            self.issue_key,
            self.title,
            self.category,
            self.severity,
            self.first_seen_at,
            self.last_seen_at,
            self.occurrence_count,
            self.affected_urls,
            self.status,
            self.owner,
            self.recommended_action,
            self.last_verified_at,
        ]

    @classmethod
    def from_row(cls, row: List[Any]) -> IssueRecord:
        """Construct IssueRecord from a spreadsheet row."""
        return cls(
            issue_key=str(row[0]) if len(row) > 0 else "",
            title=str(row[1]) if len(row) > 1 else "",
            category=str(row[2]) if len(row) > 2 else "",
            severity=str(row[3]) if len(row) > 3 else "",
            first_seen_at=str(row[4]) if len(row) > 4 else "",
            last_seen_at=str(row[5]) if len(row) > 5 else "",
            occurrence_count=int(row[6]) if len(row) > 6 and str(row[6]).isdigit() else 1,
            affected_urls=str(row[7]) if len(row) > 7 else "",
            status=str(row[8]) if len(row) > 8 else "open",
            owner=str(row[9]) if len(row) > 9 else "unassigned",
            recommended_action=str(row[10]) if len(row) > 10 else "",
            last_verified_at=str(row[11]) if len(row) > 11 else "",
        )


@dataclass
class URLInventoryRecord:
    """Row record corresponding to the URL_Inventory Google Sheets tab."""
    url: str
    page_type: str       # homepage, product, calculator, contact, etc.
    priority: str        # P0, P1, P2, P3
    enabled: bool        # True / False
    test_profile: str    # desktop, mobile
    owner: str
    last_tested_at: str = ""  # ISO 8601 UTC or empty

    def to_row(self) -> List[Any]:
        return [
            self.url,
            self.page_type,
            self.priority,
            "TRUE" if self.enabled else "FALSE",
            self.test_profile,
            self.owner,
            self.last_tested_at,
        ]

    @classmethod
    def from_row(cls, row: List[Any]) -> URLInventoryRecord:
        """Construct URLInventoryRecord from a spreadsheet row."""
        enabled_val = True
        if len(row) > 3:
            raw_en = str(row[3]).strip().upper()
            enabled_val = raw_en in ("TRUE", "1", "YES")
        return cls(
            url=str(row[0]) if len(row) > 0 else "",
            page_type=str(row[1]) if len(row) > 1 else "generic",
            priority=str(row[2]) if len(row) > 2 else "P1",
            enabled=enabled_val,
            test_profile=str(row[4]) if len(row) > 4 else "desktop",
            owner=str(row[5]) if len(row) > 5 else "unassigned",
            last_tested_at=str(row[6]) if len(row) > 6 else "",
        )


class IssueRegistry:
    """
    Manages state, lifecycle, and updates for the Issue Register.
    """

    def __init__(self, existing_issues: Optional[Dict[str, IssueRecord]] = None):
        # Keyed by issue_key
        self.issues: Dict[str, IssueRecord] = existing_issues or {}
        # Track ingested test_run_ids to guarantee idempotency
        self.processed_test_runs: Set[str] = set()

    @classmethod
    def load_from_rows(cls, rows: List[List[Any]]) -> IssueRegistry:
        """Build registry instance from existing Google Sheets table rows."""
        issues: Dict[str, IssueRecord] = {}
        for row in rows:
            if not row or not row[0] or str(row[0]).strip().lower() in ("issue_key", ""):
                continue
            record = IssueRecord.from_row(row)
            if record.issue_key:
                issues[record.issue_key] = record
        return cls(existing_issues=issues)

    def process_normalized_report(self, report: NormalizedReport) -> List[IssueRecord]:
        """
        Incorporate findings from a normalized report into the registry.
        Returns list of updated or newly created IssueRecord objects.
        """
        test_run = report.test_run
        test_run_id = test_run.test_run_id

        if test_run_id in self.processed_test_runs:
            logger.info(f"Test run '{test_run_id}' already processed in registry. Skipping duplicate.")
            return list(self.issues.values())

        # Group findings in this run by issue_key so that multiple findings
        # with the same issue_key within ONE run only increment occurrence once.
        run_findings_by_key: Dict[str, List[FindingRecord]] = {}
        for f in report.findings:
            run_findings_by_key.setdefault(f.issue_key, []).append(f)

        updated_records: List[IssueRecord] = []

        for issue_key, findings in run_findings_by_key.items():
            primary_finding = findings[0]
            detected_at = primary_finding.detected_at
            finding_url = primary_finding.url

            if issue_key in self.issues:
                # Update existing issue
                existing = self.issues[issue_key]

                # Update timestamps: first_seen_at remains minimum; last_seen_at advances
                first_seen = min(existing.first_seen_at, detected_at) if existing.first_seen_at else detected_at
                last_seen = max(existing.last_seen_at, detected_at) if existing.last_seen_at else detected_at

                # Merge unique affected URLs
                urls = set(u.strip() for u in existing.affected_urls.split(",") if u.strip())
                if finding_url:
                    urls.add(finding_url)
                affected_urls_str = ", ".join(sorted(urls))

                # Increment occurrence count for this new run observation
                new_occurrence_count = existing.occurrence_count + 1

                # Reopen if previously resolved
                new_status = existing.status
                if existing.status == "resolved":
                    new_status = "reopened"
                    logger.warning(f"Issue '{issue_key}' was previously resolved but observed again. Reopening.")

                updated = IssueRecord(
                    issue_key=issue_key,
                    title=existing.title or primary_finding.title,
                    category=existing.category or primary_finding.category,
                    severity=existing.severity or primary_finding.severity,
                    first_seen_at=first_seen,
                    last_seen_at=last_seen,
                    occurrence_count=new_occurrence_count,
                    affected_urls=affected_urls_str,
                    status=new_status,
                    owner=existing.owner,
                    recommended_action=existing.recommended_action or primary_finding.suggested_action,
                    last_verified_at=existing.last_verified_at,
                )
                self.issues[issue_key] = updated
                updated_records.append(updated)
            else:
                # Create brand new issue record
                new_issue = IssueRecord(
                    issue_key=issue_key,
                    title=primary_finding.title,
                    category=primary_finding.category,
                    severity=primary_finding.severity,
                    first_seen_at=detected_at,
                    last_seen_at=detected_at,
                    occurrence_count=1,
                    affected_urls=finding_url,
                    status="open",
                    owner="unassigned",
                    recommended_action=primary_finding.suggested_action,
                    last_verified_at="",
                )
                self.issues[issue_key] = new_issue
                updated_records.append(new_issue)

        # Mark test run as ingested
        self.processed_test_runs.add(test_run_id)
        return updated_records

    def resolve_issue(
        self,
        issue_key: str,
        resolution_note: str,
        verified_at: Optional[str] = None,
        verifier: str = "automated_retest",
    ) -> IssueRecord:
        """
        Explicitly mark an issue as resolved after confirmation or clean retest.
        An issue is NEVER resolved simply because it was absent in a subsequent run.
        """
        if issue_key not in self.issues:
            raise KeyError(f"Issue '{issue_key}' does not exist in registry.")

        now_utc = verified_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        existing = self.issues[issue_key]

        action_note = existing.recommended_action
        if resolution_note:
            action_note = f"{action_note} [Resolved by {verifier}: {resolution_note}]".strip()

        resolved = IssueRecord(
            issue_key=existing.issue_key,
            title=existing.title,
            category=existing.category,
            severity=existing.severity,
            first_seen_at=existing.first_seen_at,
            last_seen_at=existing.last_seen_at,
            occurrence_count=existing.occurrence_count,
            affected_urls=existing.affected_urls,
            status="resolved",
            owner=existing.owner,
            recommended_action=action_note,
            last_verified_at=now_utc,
        )
        self.issues[issue_key] = resolved
        logger.info(f"Issue '{issue_key}' explicitly marked resolved at {now_utc}.")
        return resolved

    def get_all_issues(self) -> List[IssueRecord]:
        """Return all registered issues sorted by last_seen_at descending."""
        return sorted(self.issues.values(), key=lambda i: i.last_seen_at, reverse=True)
