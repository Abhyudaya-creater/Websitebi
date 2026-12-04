"""
Run diagnostic evaluation across the 5 mandatory URLs in dry-run mode.
Captures live telemetry, executes HealthClassifier, and saves full evaluation data.
"""

import asyncio
import json
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.standalone_runner import StandaloneRunner
from src.normalize_report import normalize_report

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("evaluate_five_urls")

EVALUATION_URLS = [
    "https://myklaticrete.com/",
    "https://myklaticrete.com/locate-dealer/",
    "https://myklaticrete.com/product-category/tile-adhesive/",
    "https://myklaticrete.com/product-category/tile-grout/",
    "https://myklaticrete.com/contact-us/",
]


async def run_evaluation():
    runner = StandaloneRunner(dry_run=True)
    results = []

    print("=" * 80)
    print("STARTING 5-URL LIVE DIAGNOSTIC AUDIT (DRY-RUN MODE)")
    print("=" * 80)

    for idx, url in enumerate(EVALUATION_URLS, 1):
        print(f"\n[{idx}/5] Navigating and testing: {url}")
        try:
            raw_report, ingestion_res, _ = await runner.run_end_to_end(url=url, timeout_ms=35000)
            norm = normalize_report(raw_report)
            ha = norm.health_assessment

            eval_entry = {
                "url": url,
                "test_run_id": raw_report["test_run_id"],
                "final_url": raw_report["final_url"],
                "http_status": raw_report.get("main_document_status"),
                "duration_ms": raw_report.get("duration_ms"),
                "page_title": raw_report.get("page_title"),
                "console_errors_count": len(raw_report.get("console_errors", [])),
                "failed_requests_count": len(raw_report.get("failed_requests", [])),
                "seo_signals": raw_report.get("seo_signals", {}),
                "accessibility_signals": raw_report.get("accessibility_signals", {}),
                "functional_checks": raw_report.get("functional_checks", {}),
                "health_assessment": ha.to_dict() if ha else {},
                "findings": [
                    {
                        "category": f.primary_category,
                        "legacy_category": f.category,
                        "severity": f.severity,
                        "title": f.title,
                        "confidence": f.confidence,
                        "priority": f.business_priority,
                        "business_impact": f.business_impact,
                        "recommended_action": f.recommended_action,
                        "classification_reason": f.classification_reason,
                    }
                    for f in norm.findings
                ],
            }
            results.append(eval_entry)
            print(f"  Result: {ha.overall_status.value} (Priority: {ha.highest_priority.value}) | Findings: {len(norm.findings)}")
            print(f"  Core: {ha.core_reliability.status} | Mkt: {ha.marketing_measurement.status} | Perf: {ha.performance.status} | SEO: {ha.seo.status} | A11y: {ha.accessibility.status}")

        except Exception as exc:
            logger.error(f"Failed evaluation for {url}: {exc}")
            results.append({
                "url": url,
                "error": str(exc),
                "status": "ERROR",
            })

    output_path = PROJECT_ROOT / "reports" / "five_url_evaluation_data.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("\n" + "=" * 80)
    print(f"AUDIT COMPLETE. Saved evaluation data to: {output_path}")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_evaluation())
