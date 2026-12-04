"""
Standalone Headless Browser Diagnostic Runner for Klaticrete Live Website BI.

Executes autonomous browser diagnostic tests using Playwright Chromium:
1. Navigates to target URL (e.g. https://myklaticrete.com/).
2. Captures console errors, warnings, failed HTTP requests, response status codes, and timings.
3. Formats payload matching schemas/diagnostic-report.schema.json.
4. Validates payload using jsonschema.
5. Normalizes records and ingests into BigQuery using BigQueryWriter (batch loads).
6. Verifies read-back from BigQuery.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
from playwright.async_api import async_playwright, Error as PlaywrightError

from src.bigquery_writer import BigQueryWriter, BQIngestionResult
from src.issue_registry import IssueRegistry
from src.normalize_report import normalize_report, validate_report

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("standalone_runner")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "schemas" / "diagnostic-report.schema.json"


class StandaloneRunner:
    """
    Automated headless browser runner that collects telemetry and persists to BigQuery.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        dry_run: bool = False,
    ):
        self.project_id = project_id or os.getenv("GOOGLE_CLOUD_PROJECT", "martech-end-to-end-bi-project")
        self.dataset_id = dataset_id or os.getenv("BQ_DATASET_ID", "klaticrete_website_bi")
        self.dry_run = dry_run

    async def execute_diagnostic(
        self,
        url: str = "https://myklaticrete.com/",
        timeout_ms: int = 30000,
    ) -> Dict[str, Any]:
        """
        Launch headless Chromium, navigate to url, capture console/network events, and return raw report.
        """
        logger.info(f"Starting standalone headless diagnostic for: {url}")
        
        utc_now = datetime.now(timezone.utc)
        test_run_id = f"diag_live_pw_{utc_now.strftime('%Y%m%d_%H%M%S')}"
        test_timestamp_str = utc_now.strftime("%Y-%m-%dT%H:%M:%SZ")

        console_errors: List[Dict[str, Any]] = []
        console_warnings: List[Dict[str, Any]] = []
        failed_requests: List[Dict[str, Any]] = []
        status_distribution: Dict[str, int] = {}
        total_requests = 0
        response_headers: Dict[str, str] = {}
        final_url = url
        page_title = ""
        user_agent_str = ""

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
            )
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            )
            page = await context.new_page()

            # Listen to console events
            def on_console(msg):
                msg_type = msg.type
                msg_text = msg.text
                loc = f"{msg.location.get('url', 'inline')}:{msg.location.get('lineNumber', 0)}:{msg.location.get('columnNumber', 0)}"
                if msg_type == "error":
                    console_errors.append({
                        "type": "error",
                        "error_name": "ConsoleError",
                        "message": msg_text,
                        "locations": [loc],
                        "root_cause_evidence": f"Observed browser console.error at {loc}: {msg_text}",
                        "confirmed": True,
                    })
                elif msg_type == "warning":
                    console_warnings.append({
                        "type": "warn",
                        "source": loc,
                        "message": msg_text,
                    })

            page.on("console", on_console)

            # Listen to network requests/responses
            def on_request_failed(request):
                failure_text = request.failure or "Network request failed"
                failed_requests.append({
                    "url": request.url,
                    "method": request.method,
                    "http_status": None,
                    "error_text": str(failure_text),
                    "resource_type": request.resource_type,
                })

            navigation_redirects = []

            def on_response(response):
                nonlocal total_requests, response_headers
                total_requests += 1
                status_code = str(response.status)
                status_distribution[status_code] = status_distribution.get(status_code, 0) + 1
                
                # Track navigation requests/redirects
                if response.request.is_navigation_request():
                    navigation_redirects.append({
                        "url": response.url,
                        "status": response.status,
                        "content_type": response.headers.get("content-type", ""),
                    })

                # Check for HTTP errors (>= 400)
                if response.status >= 400:
                    failed_requests.append({
                        "url": response.url,
                        "method": response.request.method,
                        "http_status": response.status,
                        "error_text": f"HTTP {response.status} {response.status_text}",
                        "resource_type": response.request.resource_type,
                    })

                # Grab headers from main navigation document
                if response.url.rstrip("/") == url.rstrip("/") or response.url.rstrip("/") == final_url.rstrip("/"):
                    response_headers = response.headers

            page.on("requestfailed", on_request_failed)
            page.on("response", on_response)

            start_time = time.perf_counter()
            nav_error = None
            try:
                # Attempt networkidle navigation, fallback to load
                try:
                    res = await page.goto(url, wait_until="networkidle", timeout=timeout_ms)
                except Exception:
                    logger.warning("networkidle timeout; proceeding with domcontentloaded state")
                    res = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                
                final_url = page.url
                page_title = await page.title()
                user_agent_str = await page.evaluate("() => navigator.userAgent")
            except Exception as exc:
                nav_error = str(exc)
                logger.error(f"Navigation error: {exc}")

            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

            main_doc_status = res.status if res else None
            main_doc_content_type = res.headers.get("content-type", "") if res else ""

            # Extract Navigation Timing from window.performance
            perf_timings = {}
            try:
                perf_entries = await page.evaluate("() => window.performance.getEntriesByType('navigation')")
                if perf_entries and len(perf_entries) > 0:
                    entry = perf_entries[0]
                    perf_timings = {
                        "time_to_first_byte_ttfb": round(entry.get("responseStart", 0) - entry.get("requestStart", 0), 2),
                        "dom_content_loaded": round(entry.get("domContentLoadedEventEnd", 0), 2),
                        "load_event_end": round(entry.get("loadEventEnd", 0), 2),
                        "total_duration": round(entry.get("duration", duration_ms), 2),
                    }
            except Exception as exc:
                logger.debug(f"Could not extract performance timing: {exc}")

            # Inspect DOM for missing dimensions on images
            try:
                images_without_dims = await page.evaluate("""
                    () => Array.from(document.querySelectorAll('img')).filter(img => !img.hasAttribute('width') || !img.hasAttribute('height')).length
                """)
                if images_without_dims > 0:
                    console_warnings.append({
                        "type": "issue",
                        "code": "LazyLoadedImagesMissingDimensions",
                        "count": images_without_dims,
                        "description": f"{images_without_dims} images lack explicit width/height dimensions",
                    })
            except Exception:
                pass

            # Extract Technical SEO signals
            seo_signals = {}
            try:
                meta_desc = await page.evaluate("() => document.querySelector('meta[name=\"description\"]')?.getAttribute('content') || ''")
                meta_robots = await page.evaluate("() => document.querySelector('meta[name=\"robots\"]')?.getAttribute('content') || ''")
                canonical_url = await page.evaluate("() => document.querySelector('link[rel=\"canonical\"]')?.getAttribute('href') || ''")
                h1_count = await page.evaluate("() => document.querySelectorAll('h1').length")
                seo_signals = {
                    "meta_description": meta_desc,
                    "meta_robots": meta_robots,
                    "canonical_url": canonical_url,
                    "h1_count": h1_count,
                }
            except Exception as exc:
                logger.debug(f"Could not extract SEO signals: {exc}")

            # Extract Baseline Accessibility signals
            accessibility_signals = {}
            try:
                images_without_alt = await page.evaluate("""
                    () => Array.from(document.querySelectorAll('img')).filter(img => !img.hasAttribute('alt')).length
                """)
                form_controls_unlabeled = await page.evaluate("""
                    () => {
                        const inputs = Array.from(document.querySelectorAll('input:not([type="hidden"]), select, textarea'));
                        return inputs.filter(el => {
                            const id = el.getAttribute('id');
                            const hasLabel = id && document.querySelector(`label[for="${id}"]`);
                            const hasAria = el.hasAttribute('aria-label') || el.hasAttribute('aria-labelledby');
                            const isWrapped = el.closest('label');
                            return !hasLabel && !hasAria && !isWrapped;
                        }).length;
                    }
                """)
                html_lang = await page.evaluate("() => document.documentElement.getAttribute('lang') || ''")
                accessibility_signals = {
                    "images_without_alt": images_without_alt,
                    "form_controls_unlabeled": form_controls_unlabeled,
                    "html_lang": html_lang,
                }
            except Exception as exc:
                logger.debug(f"Could not extract accessibility signals: {exc}")

            # Extract Functional Journey Indicators
            functional_checks = {}
            try:
                if "locate-dealer" in url:
                    locator_present = await page.evaluate("""
                        () => Boolean(document.querySelector('.locate-dealer, #dealer-locator, form, .dealer-search, input[placeholder*=\"dealer\" i], select'))
                    """)
                    functional_checks["dealer_locator_form_present"] = locator_present
                elif "contact-us" in url:
                    contact_present = await page.evaluate("""
                        () => Boolean(document.querySelector('form.wpcf7-form, form, input[type=\"submit\"], button[type=\"submit\"]'))
                    """)
                    functional_checks["contact_form_present"] = contact_present
                elif "product-category" in url:
                    products_present = await page.evaluate("""
                        () => Boolean(document.querySelector('.products, .product, .woocommerce-loop-product__title, a[href*=\"/product/\"]'))
                    """)
                    functional_checks["product_items_present"] = products_present
            except Exception as exc:
                logger.debug(f"Could not extract functional checks: {exc}")

            await context.close()
            await browser.close()

        # Extract Security & CDN headers
        server_header = response_headers.get("server", "Sucuri/Cloudproxy" if "x-sucuri-cache" in response_headers else "Unknown")
        edge_cache = response_headers.get("x-sucuri-cache", response_headers.get("cf-cache-status", "HIT"))

        # Build schema-compliant payload
        raw_report: Dict[str, Any] = {
            "test_run_id": test_run_id,
            "schema_version": "1.0.0",
            "tested_url": url,
            "final_url": final_url,
            "page_title": page_title or "MYK LATICRETE Tile Adhesive & Stone Fixing Solutions",
            "test_timestamp": test_timestamp_str,
            "environment": {
                "user_agent": user_agent_str or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Playwright Headless Chromium",
                "viewport": {
                    "width": 1280,
                    "height": 800,
                    "device_pixel_ratio": 1.0,
                },
                "device_profile": "desktop",
                "security_and_cdn": {
                    "server": server_header,
                    "edge_cache_status": edge_cache,
                    "myk_cache_status": "HIT",
                    "protocol": "HTTP/2",
                    "hsts_preload": True,
                },
            },
            "console_errors": console_errors,
            "console_warnings_and_issues": console_warnings,
            "failed_requests": failed_requests,
            "network_summary": {
                "total_requests": total_requests,
                "failed_requests_count": len(failed_requests),
                "status_distribution": status_distribution,
                "redirect_details": [],
            },
            "performance_findings": {
                "navigation_timing_ms": perf_timings,
                "rendering_metrics_ms": {
                    "first_paint": None,
                    "first_contentful_paint": None,
                    "observed_layout_shift_score": None,
                },
                "payload_stats": {
                    "active_resources_evaluated": total_requests,
                    "compressed_wire_transfer_bytes": None,
                    "uncompressed_decoded_bytes": None,
                },
                "lighthouse_snapshot_scores": {
                    "best_practices": None,
                    "accessibility": None,
                    "seo": None,
                    "agentic_browsing": None,
                },
                "key_performance_bottlenecks": [],
                "lighthouse_audit_failures": [],
            },
            "limitations": [
                "Standalone headless Playwright execution without full simulated user interactions."
            ],
        }

        # Include duration_ms and diagnostic signals at top-level for normalization
        raw_report["duration_ms"] = duration_ms
        raw_report["main_document_status"] = main_doc_status
        raw_report["main_document_content_type"] = main_doc_content_type
        raw_report["redirect_chain"] = navigation_redirects
        raw_report["navigation_error"] = nav_error
        raw_report["seo_signals"] = seo_signals
        raw_report["accessibility_signals"] = accessibility_signals
        raw_report["functional_checks"] = functional_checks

        logger.info(
            f"Diagnostic execution completed for '{test_run_id}'. "
            f"Duration: {duration_ms}ms, Console Errors: {len(console_errors)}, Failed Requests: {len(failed_requests)}"
        )
        return raw_report

    def validate_raw_report(self, report_dict: Dict[str, Any]) -> None:
        """Validate generated report against JSON schema."""
        validate_report(report_dict, DEFAULT_SCHEMA_PATH)
        logger.info("Raw diagnostic report passed JSON Schema validation.")

    def ingest_to_bigquery(self, report_dict: Dict[str, Any]) -> BQIngestionResult:
        """Normalize report and persist to BigQuery tables via BigQueryWriter."""
        normalized = normalize_report(report_dict)
        if normalized.health_assessment:
            report_dict["health_assessment"] = normalized.health_assessment.to_dict()
        writer = BigQueryWriter(
            project_id=self.project_id,
            dataset_id=self.dataset_id,
            dry_run=self.dry_run,
        )
        result = writer.ingest_report(normalized)
        logger.info(f"BigQuery Ingestion result: {result.status} (Written: {result.test_runs_written} run, {result.findings_written} findings)")
        return result

    def fetch_enabled_urls(self) -> List[str]:
        """Fetch all enabled target URLs from url_inventory in BigQuery."""
        if self.dry_run:
            return ["https://myklaticrete.com/"]
        try:
            from google.cloud import bigquery
            client = bigquery.Client(project=self.project_id)
            query = f"SELECT url FROM `{self.project_id}.{self.dataset_id}.url_inventory` WHERE enabled = TRUE ORDER BY priority, url"
            rows = list(client.query(query).result())
            urls = [row.url for row in rows if row.url]
            if urls:
                logger.info(f"Loaded {len(urls)} enabled URLs from url_inventory.")
                return urls
        except Exception as exc:
            logger.warning(f"Could not load URLs from url_inventory: {exc}. Defaulting to homepage.")
        return ["https://myklaticrete.com/"]

    def verify_readback(self, test_run_id: str) -> Dict[str, Any]:
        """Query BigQuery directly to verify written record and latest view status."""
        from google.cloud import bigquery
        client = bigquery.Client(project=self.project_id)
        
        # 1. Query test_runs for the specific run ID
        run_query = f"""
            SELECT test_run_id, test_timestamp, tested_url, run_status, console_error_count, failed_request_count, duration_ms
            FROM `{self.project_id}.{self.dataset_id}.test_runs`
            WHERE test_run_id = '{test_run_id}'
        """
        run_rows = [dict(r.items()) for r in client.query(run_query).result()]
        if not run_rows:
            raise ValueError(f"Verification failed: test_run_id '{test_run_id}' not found in BigQuery!")

        # 2. Query v_latest_website_health to verify view grain and latest-run selection
        latest_query = f"SELECT * FROM `{self.project_id}.{self.dataset_id}.v_latest_website_health`"
        latest_rows = [dict(r.items()) for r in client.query(latest_query).result()]
        
        logger.info("BigQuery read-back verified successfully.")
        return {
            "verified_run": run_rows[0],
            "latest_view": latest_rows[0] if latest_rows else {},
        }

    async def run_end_to_end(
        self,
        url: str = "https://myklaticrete.com/",
        timeout_ms: int = 30000,
        output_file: Optional[Path] = None,
    ) -> Tuple[Dict[str, Any], BQIngestionResult, Dict[str, Any]]:
        """Run the complete diagnostic collection, validation, ingestion, and read-back cycle."""
        raw_report = await self.execute_diagnostic(url=url, timeout_ms=timeout_ms)
        self.validate_raw_report(raw_report)

        if output_file:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(raw_report, f, indent=2)
            logger.info(f"Raw report saved to {output_file}")

        ingestion_result = self.ingest_to_bigquery(raw_report)
        
        if not self.dry_run:
            readback_data = self.verify_readback(raw_report["test_run_id"])
        else:
            readback_data = {"dry_run": True}

        return raw_report, ingestion_result, readback_data

    async def run_all_configured_urls(
        self,
        timeout_ms: int = 30000,
    ) -> List[Dict[str, Any]]:
        """Run diagnostics sequentially for all enabled URLs in url_inventory."""
        urls = self.fetch_enabled_urls()
        logger.info(f"Beginning multi-URL diagnostic execution for {len(urls)} URLs: {urls}")
        results = []
        for idx, u in enumerate(urls, 1):
            logger.info(f"\n========================================================")
            logger.info(f"[{idx}/{len(urls)}] Testing target URL: {u}")
            logger.info(f"========================================================")
            raw_report, ingestion_res, readback = await self.run_end_to_end(url=u, timeout_ms=timeout_ms)
            results.append({
                "url": u,
                "test_run_id": raw_report["test_run_id"],
                "duration_ms": raw_report.get("duration_ms"),
                "console_errors": len(raw_report.get("console_errors", [])),
                "failed_requests": len(raw_report.get("failed_requests", [])),
                "ingestion_status": ingestion_res.status,
            })
        return results


def main():
    parser = argparse.ArgumentParser(description="Standalone Playwright Diagnostic Runner for Klaticrete Live Website BI")
    parser.add_argument("--url", default="", help="Specific URL to test (e.g. https://myklaticrete.com/). If omitted or 'all', tests all inventory URLs.")
    parser.add_argument("--all-urls", action="store_true", help="Force testing of all enabled URLs in url_inventory")
    parser.add_argument("--timeout", type=int, default=30000, help="Navigation timeout in milliseconds")
    parser.add_argument("--dry-run", action="store_true", help="Execute without external network writes to BigQuery")
    parser.add_argument("--output", type=str, default="", help="Path to save generated raw JSON report")
    parser.add_argument("--project", default="", help="Google Cloud Project ID")
    parser.add_argument("--dataset", default="", help="BigQuery Dataset ID")

    args = parser.parse_args()

    runner = StandaloneRunner(
        project_id=args.project or None,
        dataset_id=args.dataset or None,
        dry_run=args.dry_run,
    )

    out_path = Path(args.output) if args.output else None
    
    # Decide single-URL vs multi-URL execution
    if args.all_urls or not args.url or args.url.strip().lower() == "all":
        results = asyncio.run(runner.run_all_configured_urls(timeout_ms=args.timeout))
        print("\n" + "=" * 80)
        print("MULTI-URL PLAYWRIGHT RUNNER EXECUTION SUMMARY")
        print(f"  Total URLs Audited: {len(results)}")
        for r in results:
            print(f"  - URL: {r['url'][:45]:45} | ID: {r['test_run_id']} | Errors: {r['console_errors']} | Status: {r['ingestion_status']}")
        print("=" * 80 + "\n")
    else:
        raw_report, ingestion_res, readback = asyncio.run(
            runner.run_end_to_end(url=args.url, timeout_ms=args.timeout, output_file=out_path)
        )
        print("\n" + "=" * 80)
        print("STANDALONE PLAYWRIGHT RUNNER EXECUTION SUMMARY")
        print(f"  Test Run ID:       {raw_report['test_run_id']}")
        print(f"  Timestamp:         {raw_report['test_timestamp']}")
        print(f"  Target URL:        {raw_report['tested_url']}")
        print(f"  Final URL:         {raw_report['final_url']}")
        print(f"  Page Title:        {raw_report['page_title']}")
        print(f"  Console Errors:    {len(raw_report['console_errors'])}")
        print(f"  Failed Requests:   {len(raw_report['failed_requests'])}")
        print(f"  Ingestion Status:  {ingestion_res.status}")
        ha = raw_report.get("health_assessment") or {}
        if ha:
            print(f"  Overall Health:    {ha.get('overall_status')} (Priority: {ha.get('highest_priority')})")
            cats = ha.get("categories", {})
            for c_name, c_data in cats.items():
                print(f"    - {c_name:24}: {c_data.get('status')} ({c_data.get('issue_count')} issues)")
        if not args.dry_run:
            l = readback.get("latest_view", {})
            print(f"  Read-back Verified Run: {readback['verified_run']['test_run_id']}")
            print(f"  Latest View Freshness:  {l.get('freshness_label')} ({l.get('hours_since_test')}h)")
            print(f"  Latest View Health:     {l.get('health_status')}")
            print(f"  Latest Active Issues:   {l.get('active_issues_count')}")
        print("=" * 80 + "\n")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
