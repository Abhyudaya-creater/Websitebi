"""
Command-line interface for the Klaticrete Live Website BI diagnostic pipeline.

Supports ingesting diagnostic results into Google BigQuery or Google Sheets.

Usage:
  python -m src.cli validate --file fixtures/sample_diagnostic_report.json
  python -m src.cli ingest --file fixtures/sample_diagnostic_report.json --dest bigquery
  python -m src.cli ingest --file fixtures/sample_diagnostic_report.json --dest sheets --dry-run
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from src.bigquery_writer import BigQueryWriter
from src.issue_registry import IssueRegistry
from src.normalize_report import normalize_report, validate_report
from src.sheets_writer import SheetsWriter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("klaticrete_pipeline")


def cmd_validate(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        logger.error(f"File not found: {path}")
        return 1

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        validate_report(data)
        logger.info(f"SUCCESS: Report '{path.name}' is valid according to diagnostic-report.schema.json.")
        return 0
    except Exception as exc:
        logger.error(f"VALIDATION FAILED for '{path.name}': {exc}")
        return 1


def cmd_ingest(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        logger.error(f"File not found: {path}")
        return 1

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        logger.info(f"Normalizing report from '{path.name}'...")
        normalized = normalize_report(data)
        logger.info(
            f"Normalized run '{normalized.test_run.test_run_id}': "
            f"{len(normalized.findings)} findings extracted."
        )

        dest = args.dest.lower()

        if dest == "bigquery":
            project_id = args.project or os.getenv("GOOGLE_CLOUD_PROJECT", "martech-end-to-end-bi-project")
            dataset_id = args.dataset or os.getenv("BQ_DATASET_ID", "klaticrete_website_bi")
            logger.info(f"Ingesting into BigQuery ({project_id}.{dataset_id})...")
            bq_writer = BigQueryWriter(project_id=project_id, dataset_id=dataset_id, dry_run=args.dry_run)
            result = bq_writer.ingest_report(normalized)

            if not args.dry_run and result.status == "INGESTED":
                ver = bq_writer.read_back_verification(normalized.test_run.test_run_id)
                logger.info(
                    f"Read-back verified: TestRun found={ver['test_run_found']}, "
                    f"Findings verified={ver['findings_count']}, "
                    f"Registered Issues={ver['total_registered_issues']}"
                )
        else:
            logger.info("Ingesting into Google Sheets...")
            writer = SheetsWriter(dry_run=args.dry_run)
            result = writer.ingest_report(normalized)

        print("\n" + "=" * 50)
        print("INGESTION RESULT:")
        print(f"  Destination:       {dest.upper()}")
        print(f"  Test Run ID:       {result.test_run_id}")
        print(f"  Status:            {result.status}")
        print(f"  Dry Run:           {result.dry_run}")
        print(f"  Test Runs Written: {result.test_runs_written}")
        print(f"  Findings Written:  {result.findings_written}")
        print(f"  Issues Updated:    {result.issues_updated}")
        print("=" * 50 + "\n")
        return 0
    except Exception as exc:
        logger.error(f"INGESTION FAILED: {exc}")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Klaticrete Live Website BI Diagnostic Pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Validate subcommand
    val_parser = subparsers.add_parser("validate", help="Validate a diagnostic report against JSON schema")
    val_parser.add_argument("--file", required=True, help="Path to diagnostic report JSON file")

    # Ingest subcommand
    ing_parser = subparsers.add_parser("ingest", help="Ingest a diagnostic report into BigQuery or Google Sheets")
    ing_parser.add_argument("--file", required=True, help="Path to diagnostic report JSON file")
    ing_parser.add_argument(
        "--dest",
        choices=["bigquery", "sheets"],
        default="bigquery",
        help="Destination data store: 'bigquery' (default) or 'sheets'",
    )
    ing_parser.add_argument("--project", default=None, help="GCP project ID for BigQuery")
    ing_parser.add_argument("--dataset", default=None, help="BigQuery dataset ID")
    ing_parser.add_argument("--dry-run", action="store_true", default=False, help="Simulate ingestion without writing")

    args = parser.parse_args()
    if args.command == "validate":
        return cmd_validate(args)
    elif args.command == "ingest":
        return cmd_ingest(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
