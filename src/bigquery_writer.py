"""
BigQuery Writer and Schema Manager for Klaticrete Live Website BI.

Stores diagnostic test runs, findings, and issues directly in Google BigQuery.
Provides native integration with Looker Studio and Google Sheets Connected Sheets.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from google.cloud import bigquery
from google.cloud.exceptions import NotFound

from src.issue_registry import IssueRecord, IssueRegistry, URLInventoryRecord
from src.normalize_report import FindingRecord, NormalizedReport, TestRunRecord

logger = logging.getLogger(__name__)

DEFAULT_DATASET_ID = "klaticrete_website_bi"
DEFAULT_PROJECT_ID = "martech-end-to-end-bi-project"


@dataclass
class BQIngestionResult:
    """Result returned after BigQuery ingestion."""
    test_run_id: str
    status: str  # "INGESTED", "SKIPPED_DUPLICATE", "DRY_RUN", "FAILED"
    dry_run: bool
    test_runs_written: int
    findings_written: int
    issues_updated: int
    details: Dict[str, Any] = field(default_factory=dict)


class BigQueryWriter:
    """
    Manages schemas, writes, and reads in BigQuery for the BI pipeline.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        dry_run: bool = False,
        client: Optional[bigquery.Client] = None,
    ):
        self.project_id = project_id or os.getenv("GOOGLE_CLOUD_PROJECT") or DEFAULT_PROJECT_ID
        self.dataset_id = dataset_id or os.getenv("BQ_DATASET_ID") or DEFAULT_DATASET_ID
        self.dry_run = dry_run
        self._client = client
        self._known_test_run_ids: Set[str] = set()

    @property
    def client(self) -> bigquery.Client:
        if self._client is None:
            self._client = bigquery.Client(project=self.project_id)
        return self._client

    @property
    def dataset_ref(self) -> str:
        return f"{self.project_id}.{self.dataset_id}"

    def ensure_dataset_and_tables(self) -> None:
        """Create the BigQuery dataset and tables if they do not exist."""
        if self.dry_run:
            logger.info("[DRY-RUN] Bypassing dataset and table creation.")
            return

        # 1. Dataset
        ds = bigquery.Dataset(self.dataset_ref)
        ds.location = "US"
        ds.description = "Klaticrete Live Website BI diagnostic data store"
        self.client.create_dataset(ds, exists_ok=True)
        logger.info(f"Verified dataset '{self.dataset_ref}'.")

        # 2. Table: test_runs
        schema_test_runs = [
            bigquery.SchemaField("test_run_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("test_timestamp", "TIMESTAMP", mode="REQUIRED"),
            bigquery.SchemaField("tested_url", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("final_url", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("page_title", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("browser_version", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("viewport_width", "INT64", mode="NULLABLE"),
            bigquery.SchemaField("viewport_height", "INT64", mode="NULLABLE"),
            bigquery.SchemaField("device_profile", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("run_status", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("duration_ms", "FLOAT64", mode="NULLABLE"),
            bigquery.SchemaField("console_error_count", "INT64", mode="NULLABLE"),
            bigquery.SchemaField("failed_request_count", "INT64", mode="NULLABLE"),
            bigquery.SchemaField("report_version", "STRING", mode="NULLABLE"),
        ]
        tbl_runs = bigquery.Table(f"{self.dataset_ref}.test_runs", schema=schema_test_runs)
        tbl_runs.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY, field="test_timestamp"
        )
        self.client.create_table(tbl_runs, exists_ok=True)

        # 3. Table: findings
        schema_findings = [
            bigquery.SchemaField("finding_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("test_run_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("issue_key", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("detected_at", "TIMESTAMP", mode="REQUIRED"),
            bigquery.SchemaField("url", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("category", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("severity", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("title", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("description", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("evidence", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("resource_url", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("http_status", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("confidence", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("suggested_action", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("source_tool", "STRING", mode="NULLABLE"),
        ]
        tbl_findings = bigquery.Table(f"{self.dataset_ref}.findings", schema=schema_findings)
        tbl_findings.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY, field="detected_at"
        )
        self.client.create_table(tbl_findings, exists_ok=True)

        # 4. Table: issue_register
        schema_issue_register = [
            bigquery.SchemaField("issue_key", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("title", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("category", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("severity", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("first_seen_at", "TIMESTAMP", mode="NULLABLE"),
            bigquery.SchemaField("last_seen_at", "TIMESTAMP", mode="NULLABLE"),
            bigquery.SchemaField("occurrence_count", "INT64", mode="NULLABLE"),
            bigquery.SchemaField("affected_urls", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("status", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("owner", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("recommended_action", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("last_verified_at", "TIMESTAMP", mode="NULLABLE"),
        ]
        tbl_issues = bigquery.Table(f"{self.dataset_ref}.issue_register", schema=schema_issue_register)
        self.client.create_table(tbl_issues, exists_ok=True)

        # 5. Table: url_inventory
        schema_url_inventory = [
            bigquery.SchemaField("url", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("page_type", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("priority", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("enabled", "BOOL", mode="NULLABLE"),
            bigquery.SchemaField("test_profile", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("owner", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("last_tested_at", "TIMESTAMP", mode="NULLABLE"),
        ]
        tbl_urls = bigquery.Table(f"{self.dataset_ref}.url_inventory", schema=schema_url_inventory)
        self.client.create_table(tbl_urls, exists_ok=True)
        logger.info(f"All 4 BigQuery tables verified in '{self.dataset_ref}'.")

    def fetch_existing_test_run_ids(self) -> Set[str]:
        """Query test_runs table to ensure idempotency."""
        if self._known_test_run_ids:
            return self._known_test_run_ids

        if self.dry_run:
            return self._known_test_run_ids

        query = f"SELECT test_run_id FROM `{self.dataset_ref}.test_runs`"
        try:
            results = self.client.query(query).result()
            for row in results:
                self._known_test_run_ids.add(row.test_run_id)
        except Exception as exc:
            logger.warning(f"Could not fetch test_run_ids from BigQuery: {exc}")
        return self._known_test_run_ids

    def fetch_existing_issue_registry(self) -> IssueRegistry:
        """Fetch existing issues from BigQuery issue_register and findings to ensure issue continuity."""
        issues: Dict[str, IssueRecord] = {}
        if self.dry_run:
            return IssueRegistry()
        try:
            # 1. Fetch any existing issues in issue_register
            query_issues = f"SELECT * FROM `{self.dataset_ref}.issue_register`"
            for row in self.client.query(query_issues).result():
                rec = IssueRecord(
                    issue_key=row.issue_key,
                    title=row.title or "",
                    category=row.category or "",
                    severity=row.severity or "",
                    first_seen_at=row.first_seen_at.isoformat() if hasattr(row.first_seen_at, "isoformat") else str(row.first_seen_at),
                    last_seen_at=row.last_seen_at.isoformat() if hasattr(row.last_seen_at, "isoformat") else str(row.last_seen_at),
                    occurrence_count=int(row.occurrence_count or 1),
                    affected_urls=row.affected_urls or "",
                    status=row.status or "open",
                    owner=row.owner or "unassigned",
                    recommended_action=row.recommended_action or "",
                    last_verified_at=row.last_verified_at.isoformat() if (row.last_verified_at and hasattr(row.last_verified_at, "isoformat")) else (str(row.last_verified_at) if row.last_verified_at else ""),
                )
                issues[rec.issue_key] = rec

            # 2. Backfill any historical issues found in findings that might not be in issue_register
            query_findings = f"""
                SELECT 
                    issue_key, category, severity, title, suggested_action,
                    MIN(detected_at) as first_seen, MAX(detected_at) as last_seen,
                    COUNT(DISTINCT test_run_id) as occurrences,
                    STRING_AGG(DISTINCT url, ', ') as urls
                FROM `{self.dataset_ref}.findings`
                GROUP BY issue_key, category, severity, title, suggested_action
            """
            for row in self.client.query(query_findings).result():
                if row.issue_key not in issues:
                    issues[row.issue_key] = IssueRecord(
                        issue_key=row.issue_key,
                        title=row.title or "",
                        category=row.category or "",
                        severity=row.severity or "",
                        first_seen_at=row.first_seen.isoformat() if hasattr(row.first_seen, "isoformat") else str(row.first_seen),
                        last_seen_at=row.last_seen.isoformat() if hasattr(row.last_seen, "isoformat") else str(row.last_seen),
                        occurrence_count=int(row.occurrences or 1),
                        affected_urls=row.urls or "",
                        status="open",
                        owner="unassigned",
                        recommended_action=row.suggested_action or "Investigate reported defect from browser telemetry.",
                        last_verified_at="",
                    )
            logger.info(f"Loaded {len(issues)} total issues into registry from BigQuery.")
        except Exception as exc:
            logger.warning(f"Could not fetch existing issue registry from BigQuery: {exc}")
        return IssueRegistry(existing_issues=issues)

    def update_url_inventory_tested(self, tested_url: str, test_timestamp: str) -> None:
        """Update last_tested_at for tested_url in url_inventory."""
        if self.dry_run:
            return
        try:
            query = f"SELECT * FROM `{self.dataset_ref}.url_inventory`"
            rows = [dict(r.items()) for r in self.client.query(query).result()]
            updated = False
            for r in rows:
                if r.get("last_tested_at") and hasattr(r["last_tested_at"], "isoformat"):
                    r["last_tested_at"] = r["last_tested_at"].isoformat()
                if r["url"].rstrip("/") == tested_url.rstrip("/"):
                    r["last_tested_at"] = test_timestamp
                    updated = True
            if updated:
                job_config = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
                job = self.client.load_table_from_json(rows, f"{self.dataset_ref}.url_inventory", job_config=job_config)
                job.result()
                logger.info(f"Updated url_inventory last_tested_at for '{tested_url}' to {test_timestamp}")
        except Exception as exc:
            logger.warning(f"Could not update url_inventory: {exc}")

    def ingest_report(
        self,
        report: NormalizedReport,
        issue_registry: Optional[IssueRegistry] = None,
    ) -> BQIngestionResult:
        """
        Ingest normalized diagnostic report into BigQuery tables:
        1. Checks idempotency against test_run_id
        2. Inserts row into test_runs table
        3. Inserts findings into findings table
        4. Upserts issue records into issue_register
        """
        test_run = report.test_run
        test_run_id = test_run.test_run_id

        # 1. Idempotency Check
        existing_ids = self.fetch_existing_test_run_ids()
        if test_run_id in existing_ids:
            logger.info(f"Test run '{test_run_id}' already in BigQuery. Skipping duplicate.")
            return BQIngestionResult(
                test_run_id=test_run_id,
                status="SKIPPED_DUPLICATE",
                dry_run=self.dry_run,
                test_runs_written=0,
                findings_written=0,
                issues_updated=0,
                details={"reason": f"test_run_id '{test_run_id}' already exists in BigQuery."},
            )

        # 2. Update issue registry state
        registry = issue_registry if issue_registry is not None else self.fetch_existing_issue_registry()
        updated_issues = registry.process_normalized_report(report)

        # Format records for BigQuery
        run_dict = {
            "test_run_id": test_run.test_run_id,
            "test_timestamp": test_run.test_timestamp,
            "tested_url": test_run.tested_url,
            "final_url": test_run.final_url,
            "page_title": test_run.page_title,
            "browser_version": test_run.browser_version,
            "viewport_width": test_run.viewport_width,
            "viewport_height": test_run.viewport_height,
            "device_profile": test_run.device_profile,
            "run_status": test_run.run_status,
            "duration_ms": test_run.duration_ms,
            "console_error_count": test_run.console_error_count,
            "failed_request_count": test_run.failed_request_count,
            "report_version": test_run.report_version,
        }

        findings_dicts = [
            {
                "finding_id": f.finding_id,
                "test_run_id": f.test_run_id,
                "issue_key": f.issue_key,
                "detected_at": f.detected_at,
                "url": f.url,
                "category": f.category,
                "severity": f.severity,
                "title": f.title,
                "description": f.description,
                "evidence": f.evidence,
                "resource_url": f.resource_url,
                "http_status": f.http_status,
                "confidence": f.confidence,
                "suggested_action": f.suggested_action,
                "source_tool": f.source_tool,
            }
            for f in report.findings
        ]

        issue_dicts = [
            {
                "issue_key": i.issue_key,
                "title": i.title,
                "category": i.category,
                "severity": i.severity,
                "first_seen_at": i.first_seen_at,
                "last_seen_at": i.last_seen_at,
                "occurrence_count": i.occurrence_count,
                "affected_urls": i.affected_urls,
                "status": i.status,
                "owner": i.owner,
                "recommended_action": i.recommended_action,
                "last_verified_at": i.last_verified_at or None,
            }
            for i in registry.get_all_issues()
        ]

        if self.dry_run:
            logger.info(
                f"[DRY-RUN] BigQuery ingestion simulated for test_run_id='{test_run_id}'. "
                f"Test runs: 1, Findings: {len(findings_dicts)}, Issues: {len(issue_dicts)}"
            )
            self._known_test_run_ids.add(test_run_id)
            return BQIngestionResult(
                test_run_id=test_run_id,
                status="DRY_RUN",
                dry_run=True,
                test_runs_written=1,
                findings_written=len(findings_dicts),
                issues_updated=len(updated_issues),
                details={"dataset": self.dataset_ref},
            )

        # 3. Live Batch Inserts (compatible with Google Cloud Free Tier / Sandbox)
        self.ensure_dataset_and_tables()

        # Insert test_run via batch load job
        job_run = self.client.load_table_from_json([run_dict], f"{self.dataset_ref}.test_runs")
        job_run.result()

        # Insert findings via batch load job
        if findings_dicts:
            job_findings = self.client.load_table_from_json(findings_dicts, f"{self.dataset_ref}.findings")
            job_findings.result()

        # Update issue_register via batch load job (Free tier compatible, replaces full snapshot)
        if issue_dicts:
            job_issues_config = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
            job_issues = self.client.load_table_from_json(
                issue_dicts,
                f"{self.dataset_ref}.issue_register",
                job_config=job_issues_config,
            )
            job_issues.result()

        # 4. Update url_inventory last_tested_at for tested_url
        self.update_url_inventory_tested(test_run.tested_url, test_run.test_timestamp)

        self._known_test_run_ids.add(test_run_id)
        logger.info(f"Successfully ingested '{test_run_id}' into BigQuery '{self.dataset_ref}'.")

        return BQIngestionResult(
            test_run_id=test_run_id,
            status="INGESTED",
            dry_run=False,
            test_runs_written=1,
            findings_written=len(findings_dicts),
            issues_updated=len(updated_issues),
            details={"dataset": self.dataset_ref},
        )

    def read_back_verification(self, test_run_id: str) -> Dict[str, Any]:
        """Query BigQuery to verify rows inserted for test_run_id."""
        query_runs = f"SELECT * FROM `{self.dataset_ref}.test_runs` WHERE test_run_id = @run_id"
        query_findings = f"SELECT * FROM `{self.dataset_ref}.findings` WHERE test_run_id = @run_id"
        query_issues = f"SELECT * FROM `{self.dataset_ref}.issue_register`"

        job_config = bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("run_id", "STRING", test_run_id)]
        )

        runs = list(self.client.query(query_runs, job_config=job_config).result())
        findings = list(self.client.query(query_findings, job_config=job_config).result())
        issues = list(self.client.query(query_issues).result())

        return {
            "test_run_found": len(runs) > 0,
            "test_run_row": dict(runs[0].items()) if runs else None,
            "findings_count": len(findings),
            "findings_sample": [dict(f.items()) for f in findings[:3]],
            "total_registered_issues": len(issues),
        }
