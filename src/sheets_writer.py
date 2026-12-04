"""
Google Sheets Writer for the Klaticrete Live Website BI pipeline.

Integrates with Google Sheets API using Application Default Credentials (ADC).
Supports:
- Environment variable configuration
- Full dry-run mode (zero external network writes)
- Idempotent ingestion of test_run_id
- Bounded retries with exponential backoff for transient HTTP / quota errors
- Structured logging
"""

from __future__ import annotations

import logging
import os
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from dotenv import load_dotenv

from src.issue_registry import IssueRecord, IssueRegistry, URLInventoryRecord
from src.normalize_report import FindingRecord, NormalizedReport, TestRunRecord

load_dotenv()

logger = logging.getLogger(__name__)

# Tab header definitions according to project specification
HEADERS_TEST_RUNS = [
    "test_run_id",
    "test_timestamp",
    "tested_url",
    "final_url",
    "page_title",
    "browser_version",
    "viewport_width",
    "viewport_height",
    "device_profile",
    "run_status",
    "duration_ms",
    "console_error_count",
    "failed_request_count",
    "report_version",
]

HEADERS_FINDINGS = [
    "finding_id",
    "test_run_id",
    "issue_key",
    "detected_at",
    "url",
    "category",
    "severity",
    "title",
    "description",
    "evidence",
    "resource_url",
    "http_status",
    "confidence",
    "suggested_action",
    "source_tool",
]

HEADERS_ISSUE_REGISTER = [
    "issue_key",
    "title",
    "category",
    "severity",
    "first_seen_at",
    "last_seen_at",
    "occurrence_count",
    "affected_urls",
    "status",
    "owner",
    "recommended_action",
    "last_verified_at",
]

HEADERS_URL_INVENTORY = [
    "url",
    "page_type",
    "priority",
    "enabled",
    "test_profile",
    "owner",
    "last_tested_at",
]


@dataclass
class IngestionResult:
    """Structured report returned after writing or dry-running an ingestion."""
    test_run_id: str
    status: str  # "INGESTED", "SKIPPED_DUPLICATE", "DRY_RUN", "FAILED"
    dry_run: bool
    test_runs_written: int
    findings_written: int
    issues_updated: int
    details: Dict[str, Any] = field(default_factory=dict)


class SheetsWriter:
    """
    Manages reads and writes to Google Sheets tabs for the BI pipeline.
    """

    def __init__(
        self,
        spreadsheet_id: Optional[str] = None,
        dry_run: Optional[bool] = None,
        service: Optional[Any] = None,
        max_retries: Optional[int] = None,
        backoff_factor: Optional[float] = None,
    ):
        self.spreadsheet_id = spreadsheet_id or os.getenv("GOOGLE_SHEET_ID", "").strip()
        
        # Determine dry_run: constructor arg overrides env var
        if dry_run is not None:
            self.dry_run = dry_run
        else:
            env_dry = os.getenv("DRY_RUN", "false").strip().lower()
            self.dry_run = env_dry in ("true", "1", "yes")

        # Tab names from environment or defaults
        self.tab_test_runs = os.getenv("TAB_TEST_RUNS", "Test_Runs").strip()
        self.tab_findings = os.getenv("TAB_FINDINGS", "Findings").strip()
        self.tab_issue_register = os.getenv("TAB_ISSUE_REGISTER", "Issue_Register").strip()
        self.tab_url_inventory = os.getenv("TAB_URL_INVENTORY", "URL_Inventory").strip()

        self.max_retries = max_retries or int(os.getenv("MAX_RETRIES", "3"))
        self.backoff_factor = backoff_factor or float(os.getenv("RETRY_BACKOFF_FACTOR", "1.5"))

        # Cached test run IDs to prevent duplicate insertion
        self._known_test_run_ids: Set[str] = set()
        self._service = service

    def _get_service(self) -> Any:
        """Initialize Google Sheets API resource using Application Default Credentials."""
        if self._service is not None:
            return self._service

        if self.dry_run:
            logger.info("Dry-run mode active: bypassing Google API authentication.")
            return None

        if not self.spreadsheet_id:
            raise ValueError(
                "GOOGLE_SHEET_ID is not configured. Set the environment variable or pass spreadsheet_id."
            )

        try:
            import google.auth
            from googleapiclient.discovery import build

            scopes = ["https://www.googleapis.com/auth/spreadsheets"]
            credentials, project = google.auth.default(scopes=scopes)
            self._service = build("sheets", "v4", credentials=credentials, cache_discovery=False)
            logger.info(f"Connected to Google Sheets API using project '{project}'.")
            return self._service
        except Exception as exc:
            logger.error(f"Failed to authenticate with Google Sheets API: {exc}")
            raise RuntimeError(
                f"Google Sheets authentication error: {exc}. "
                "Ensure Google Cloud Application Default Credentials (ADC) are configured or run in dry-run mode."
            ) from exc

    def _execute_with_retry(self, request_fn: Any, operation_name: str) -> Any:
        """
        Execute a Google Sheets API request with bounded retries and exponential backoff.
        """
        for attempt in range(1, self.max_retries + 1):
            try:
                return request_fn()
            except Exception as exc:
                is_transient = False
                error_str = str(exc)

                # Check for HTTP 429, 500, 502, 503, 504 or socket errors
                for code in ("429", "500", "502", "503", "504", "RateLimit", "quota"):
                    if code.lower() in error_str.lower():
                        is_transient = True
                        break

                if attempt == self.max_retries or not is_transient:
                    logger.error(f"Operation '{operation_name}' failed permanently on attempt {attempt}: {exc}")
                    raise

                sleep_time = (self.backoff_factor ** attempt) + random.uniform(0.1, 0.5)
                logger.warning(
                    f"Transient error during '{operation_name}' on attempt {attempt}: {exc}. "
                    f"Retrying in {sleep_time:.2f}s..."
                )
                time.sleep(sleep_time)

    def fetch_existing_test_run_ids(self) -> Set[str]:
        """
        Fetch test_run_id column from the Test_Runs tab to ensure idempotency.
        """
        if self._known_test_run_ids:
            return self._known_test_run_ids

        if self.dry_run:
            return self._known_test_run_ids

        service = self._get_service()
        range_name = f"{self.tab_test_runs}!A2:A"
        try:
            def req():
                return service.spreadsheets().values().get(
                    spreadsheetId=self.spreadsheet_id, range=range_name
                ).execute()

            result = self._execute_with_retry(req, f"fetch_test_run_ids({range_name})")
            rows = result.get("values", [])
            for r in rows:
                if r and r[0]:
                    self._known_test_run_ids.add(str(r[0]).strip())
        except Exception as exc:
            logger.warning(f"Could not fetch existing test_run_ids from {self.tab_test_runs}: {exc}")

        return self._known_test_run_ids

    def fetch_issue_register_rows(self) -> List[List[Any]]:
        """Fetch existing rows from Issue_Register tab."""
        if self.dry_run:
            return []

        service = self._get_service()
        range_name = f"{self.tab_issue_register}!A2:L"
        try:
            def req():
                return service.spreadsheets().values().get(
                    spreadsheetId=self.spreadsheet_id, range=range_name
                ).execute()

            result = self._execute_with_retry(req, f"fetch_issue_register({range_name})")
            return result.get("values", [])
        except Exception as exc:
            logger.warning(f"Could not fetch existing issue register from {self.tab_issue_register}: {exc}")
            return []

    def ingest_report(
        self,
        report: NormalizedReport,
        issue_registry: Optional[IssueRegistry] = None,
    ) -> IngestionResult:
        """
        Ingest a normalized diagnostic report:
        1. Validates idempotency against known test_run_id
        2. Appends TestRunRecord to Test_Runs tab
        3. Appends FindingRecords to Findings tab
        4. Updates/Appends IssueRecords in Issue_Register tab
        5. Returns structured IngestionResult
        """
        test_run = report.test_run
        test_run_id = test_run.test_run_id

        # 1. Idempotency Check
        existing_ids = self.fetch_existing_test_run_ids()
        if test_run_id in existing_ids:
            logger.info(f"Test run '{test_run_id}' already ingested. Skipping to ensure idempotency.")
            return IngestionResult(
                test_run_id=test_run_id,
                status="SKIPPED_DUPLICATE",
                dry_run=self.dry_run,
                test_runs_written=0,
                findings_written=0,
                issues_updated=0,
                details={"reason": f"test_run_id '{test_run_id}' already exists in sheet."},
            )

        # 2. Update Issue Registry
        registry = issue_registry or IssueRegistry.load_from_rows(self.fetch_issue_register_rows())
        updated_issues = registry.process_normalized_report(report)

        test_run_rows = [test_run.to_row()]
        findings_rows = [f.to_row() for f in report.findings]
        all_issues = registry.get_all_issues()
        issue_rows = [i.to_row() for i in all_issues]

        # 3. Dry-Run Handling
        if self.dry_run:
            logger.info(
                f"[DRY-RUN] Ingestion simulated for test_run_id='{test_run_id}'. "
                f"Test_Runs rows: {len(test_run_rows)}, Findings rows: {len(findings_rows)}, "
                f"Issues tracked: {len(all_issues)}"
            )
            # Track locally in dry-run mode
            self._known_test_run_ids.add(test_run_id)
            return IngestionResult(
                test_run_id=test_run_id,
                status="DRY_RUN",
                dry_run=True,
                test_runs_written=len(test_run_rows),
                findings_written=len(findings_rows),
                issues_updated=len(updated_issues),
                details={
                    "test_run_row": test_run_rows[0],
                    "findings_sample": findings_rows[:3],
                    "total_findings": len(findings_rows),
                    "total_issues": len(all_issues),
                },
            )

        # 4. Live Writes via Google Sheets API
        service = self._get_service()

        # Append to Test_Runs
        def write_test_run():
            return service.spreadsheets().values().append(
                spreadsheetId=self.spreadsheet_id,
                range=f"{self.tab_test_runs}!A:N",
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body={"values": test_run_rows},
            ).execute()

        self._execute_with_retry(write_test_run, f"append_test_run({test_run_id})")

        # Append to Findings (if any findings produced)
        if findings_rows:
            def write_findings():
                return service.spreadsheets().values().append(
                    spreadsheetId=self.spreadsheet_id,
                    range=f"{self.tab_findings}!A:O",
                    valueInputOption="USER_ENTERED",
                    insertDataOption="INSERT_ROWS",
                    body={"values": findings_rows},
                ).execute()

            self._execute_with_retry(write_findings, f"append_findings({len(findings_rows)})")

        # Update Issue_Register tab (overwrites rows from A2 onwards to keep occurrence counts & timestamps updated)
        if issue_rows:
            def update_issues():
                return service.spreadsheets().values().update(
                    spreadsheetId=self.spreadsheet_id,
                    range=f"{self.tab_issue_register}!A2:L{len(issue_rows) + 1}",
                    valueInputOption="USER_ENTERED",
                    body={"values": issue_rows},
                ).execute()

            self._execute_with_retry(update_issues, f"update_issue_register({len(issue_rows)})")

        self._known_test_run_ids.add(test_run_id)
        logger.info(f"Successfully ingested test_run_id='{test_run_id}' into Google Sheets.")

        return IngestionResult(
            test_run_id=test_run_id,
            status="INGESTED",
            dry_run=False,
            test_runs_written=len(test_run_rows),
            findings_written=len(findings_rows),
            issues_updated=len(updated_issues),
            details={"all_issues_count": len(all_issues)},
        )
