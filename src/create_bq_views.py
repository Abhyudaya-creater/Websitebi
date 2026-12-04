"""
Create and update curated BigQuery views for Klaticrete Live Website BI.

Enforces grain, eliminates join multiplication bugs, embeds deterministic latest-run logic,
guards against negative freshness values from timezone skews, adds granular severity counts,
provides explicit Indian Standard Time (IST, Asia/Kolkata, +05:30) date and time reporting fields,
and provides a dedicated single-row latest health summary view.
"""

import logging
from google.cloud import bigquery

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("create_bq_views")

PROJECT_ID = "martech-end-to-end-bi-project"
DATASET_ID = "klaticrete_website_bi"
DATASET_REF = f"{PROJECT_ID}.{DATASET_ID}"

VIEWS = {
    "v_website_health_command_center": f"""
        SELECT
          r.test_run_id,
          r.test_timestamp,
          -- Explicit IST reporting fields (Asia/Kolkata, +05:30)
          DATETIME(r.test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,
          DATE(r.test_timestamp, 'Asia/Kolkata') AS test_date_ist,
          TIME(r.test_timestamp, 'Asia/Kolkata') AS test_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', r.test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label,
          -- Non-negative freshness guard
          GREATEST(0, TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, MINUTE)) AS minutes_since_test,
          GREATEST(0, TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, HOUR)) AS hours_since_test,
          CASE
            WHEN r.test_timestamp > CURRENT_TIMESTAMP() THEN 'Just now'
            WHEN TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, MINUTE) < 60 
              THEN CONCAT(CAST(TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, MINUTE) AS STRING), ' min ago')
            WHEN TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, HOUR) < 24 
              THEN CONCAT(CAST(TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, HOUR) AS STRING), ' hours ago')
            ELSE CONCAT(CAST(TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), r.test_timestamp, DAY) AS STRING), ' days ago')
          END AS freshness_label,
          r.tested_url,
          r.final_url,
          r.page_title,
          r.browser_version,
          r.device_profile,
          r.run_status,
          r.duration_ms,
          ROUND(r.duration_ms / 1000.0, 2) AS duration_seconds,
          r.console_error_count,
          r.failed_request_count,
          CASE
            WHEN r.failed_request_count > 0 THEN 'Critical'
            WHEN r.console_error_count > 0 THEN 'Warning'
            WHEN r.run_status = 'SUCCESS' THEN 'Healthy'
            ELSE 'Unknown'
          END AS health_status,
          -- Granular issue counts from issue register
          (SELECT COUNT(1) FROM `{DATASET_REF}.issue_register` WHERE status IN ('open', 'reopened')) AS active_issues_count,
          (SELECT COUNT(1) FROM `{DATASET_REF}.issue_register` WHERE status IN ('open', 'reopened') AND severity = 'critical') AS critical_issues_count,
          (SELECT COUNT(1) FROM `{DATASET_REF}.issue_register` WHERE status IN ('open', 'reopened') AND severity = 'high') AS high_issues_count,
          (SELECT COUNT(1) FROM `{DATASET_REF}.issue_register` WHERE status IN ('open', 'reopened') AND severity = 'medium') AS medium_issues_count,
          (SELECT COUNT(1) FROM `{DATASET_REF}.issue_register` WHERE status IN ('open', 'reopened') AND severity = 'low') AS low_issues_count,
          (SELECT COUNT(1) FROM `{DATASET_REF}.issue_register` WHERE status IN ('open', 'reopened') AND severity IN ('critical', 'high')) AS critical_high_issues_count,
          -- URL Coverage metrics (distinct enabled URLs tested in last 24h)
          (SELECT COUNT(1) FROM `{DATASET_REF}.url_inventory` WHERE enabled = TRUE) AS total_enabled_urls,
          (SELECT COUNT(DISTINCT r2.tested_url) 
           FROM `{DATASET_REF}.test_runs` r2
           INNER JOIN `{DATASET_REF}.url_inventory` u2 ON r2.tested_url = u2.url
           WHERE u2.enabled = TRUE 
             AND r2.test_run_id != 'test_001'
             AND r2.run_status = 'SUCCESS'
             AND r2.test_timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)
          ) AS total_tested_urls,
          ROUND(
            SAFE_DIVIDE(
              (SELECT COUNT(DISTINCT r2.tested_url) 
               FROM `{DATASET_REF}.test_runs` r2
               INNER JOIN `{DATASET_REF}.url_inventory` u2 ON r2.tested_url = u2.url
               WHERE u2.enabled = TRUE 
                 AND r2.test_run_id != 'test_001'
                 AND r2.run_status = 'SUCCESS'
                 AND r2.test_timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)),
              NULLIF((SELECT COUNT(1) FROM `{DATASET_REF}.url_inventory` WHERE enabled = TRUE), 0)
            ) * 100,
            1
          ) AS url_coverage_pct,
          -- Deterministic latest-run selection
          ROW_NUMBER() OVER(ORDER BY r.test_timestamp DESC) = 1 AS is_latest_run,
          ROW_NUMBER() OVER(PARTITION BY r.tested_url ORDER BY r.test_timestamp DESC) = 1 AS is_latest_url_run,
          CASE 
            WHEN r.test_run_id = 'test_001' THEN 'Synthetic Test'
            WHEN r.test_run_id LIKE 'diag_%' THEN 'Headless Lab Diagnostic'
            ELSE 'Automated Run'
          END AS run_type,
          'Browser lab test executed via headless Chrome DevTools. Not aggregate Real-User Monitoring (RUM).' AS lab_disclosure
        FROM `{DATASET_REF}.test_runs` r
        WHERE r.test_run_id != 'test_001'
    """,
    "v_latest_website_health": f"""
        SELECT *
        FROM `{DATASET_REF}.v_website_health_command_center`
        WHERE is_latest_run = TRUE
    """,
    "v_issues_and_reliability": f"""
        SELECT
          i.issue_key,
          i.title,
          i.category,
          i.severity,
          CASE
            WHEN i.severity = 'critical' THEN 1
            WHEN i.severity = 'high' THEN 2
            WHEN i.severity = 'medium' THEN 3
            WHEN i.severity = 'low' THEN 4
            ELSE 5
          END AS severity_rank,
          i.status,
          CASE WHEN i.status IN ('open', 'reopened') THEN TRUE ELSE FALSE END AS is_active,
          -- Explicit distinction between issues observed in latest test run vs historical open issues
          CASE 
            WHEN i.last_seen_at = (SELECT MAX(test_timestamp) FROM `{DATASET_REF}.test_runs` WHERE test_run_id != 'test_001') 
            THEN TRUE 
            ELSE FALSE 
          END AS observed_in_latest_run,
          i.occurrence_count,
          i.first_seen_at,
          DATETIME(i.first_seen_at, 'Asia/Kolkata') AS first_seen_ist,
          DATE(i.first_seen_at, 'Asia/Kolkata') AS first_seen_date_ist,
          i.last_seen_at,
          DATETIME(i.last_seen_at, 'Asia/Kolkata') AS last_seen_ist,
          DATE(i.last_seen_at, 'Asia/Kolkata') AS last_seen_date_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', i.last_seen_at, 'Asia/Kolkata') AS last_seen_formatted_ist,
          TIMESTAMP_DIFF(i.last_seen_at, i.first_seen_at, DAY) AS days_active,
          i.affected_urls,
          i.owner,
          i.recommended_action,
          i.last_verified_at,
          SAFE.DATETIME(SAFE_CAST(i.last_verified_at AS TIMESTAMP), 'Asia/Kolkata') AS last_verified_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.issue_register` i
    """,
    "v_performance_intelligence": f"""
        SELECT
          f.finding_id,
          f.test_run_id,
          f.detected_at,
          DATETIME(f.detected_at, 'Asia/Kolkata') AS detected_datetime_ist,
          DATE(f.detected_at, 'Asia/Kolkata') AS detected_date_ist,
          TIME(f.detected_at, 'Asia/Kolkata') AS detected_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata') AS detected_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label,
          f.url,
          f.title,
          f.description,
          f.evidence,
          f.resource_url,
          f.severity,
          f.confidence,
          f.suggested_action,
          'Headless Lab Measurement' AS measurement_type,
          'Measured via Chrome DevTools in single-session synthetic lab run; not aggregate RUM.' AS performance_disclosure
        FROM `{DATASET_REF}.findings` f
        WHERE f.category = 'performance'
    """,
    "v_technical_diagnostics": f"""
        SELECT
          f.finding_id,
          f.test_run_id,
          f.issue_key,
          f.detected_at,
          DATETIME(f.detected_at, 'Asia/Kolkata') AS detected_datetime_ist,
          DATE(f.detected_at, 'Asia/Kolkata') AS detected_date_ist,
          TIME(f.detected_at, 'Asia/Kolkata') AS detected_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata') AS detected_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label,
          f.url,
          f.category,
          f.severity,
          f.title,
          f.description,
          f.evidence,
          f.resource_url,
          f.http_status,
          f.confidence,
          f.suggested_action,
          f.source_tool,
          r.tested_url,
          r.browser_version,
          r.device_profile
        FROM `{DATASET_REF}.findings` f
        LEFT JOIN `{DATASET_REF}.test_runs` r
          ON f.test_run_id = r.test_run_id
    """,
    "v_url_coverage_trends": f"""
        SELECT
          u.url,
          u.page_type,
          u.priority,
          u.enabled,
          u.test_profile,
          u.owner,
          COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at) AS last_tested_at,
          DATETIME(COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at), 'Asia/Kolkata') AS last_tested_ist,
          DATE(COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at), 'Asia/Kolkata') AS last_tested_date_ist,
          TIME(COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at), 'Asia/Kolkata') AS last_tested_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at), 'Asia/Kolkata') AS last_tested_formatted_ist,
          CASE
            WHEN COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at) IS NULL THEN 'Never Tested'
            WHEN TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at), HOUR) <= 24 THEN 'Tested within 24h'
            WHEN TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), COALESCE((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), u.last_tested_at), DAY) <= 7 THEN 'Tested within 7d'
            ELSE 'Stale (>7d)'
          END AS freshness_status,
          (SELECT COUNT(DISTINCT r.test_run_id) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001') AS total_test_runs_count,
          (SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001') AS latest_test_timestamp,
          DATETIME((SELECT MAX(r.test_timestamp) FROM `{DATASET_REF}.test_runs` r WHERE r.tested_url = u.url AND r.test_run_id != 'test_001'), 'Asia/Kolkata') AS latest_test_datetime_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.url_inventory` u
    """
}

# Dedicated 100% backward-compatible views over raw tables
RAW_REPORTING_VIEWS = {
    "v_test_runs_ist": f"""
        SELECT
          r.test_run_id,
          r.test_timestamp,
          r.tested_url,
          r.final_url,
          r.page_title,
          r.browser_version,
          r.viewport_width,
          r.viewport_height,
          r.device_profile,
          r.run_status,
          r.duration_ms,
          r.console_error_count,
          r.failed_request_count,
          r.report_version,
          DATETIME(r.test_timestamp, 'Asia/Kolkata') AS test_datetime_ist,
          DATE(r.test_timestamp, 'Asia/Kolkata') AS test_date_ist,
          TIME(r.test_timestamp, 'Asia/Kolkata') AS test_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', r.test_timestamp, 'Asia/Kolkata') AS test_timestamp_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.test_runs` r
    """,
    "v_findings_ist": f"""
        SELECT
          f.finding_id,
          f.test_run_id,
          f.issue_key,
          f.detected_at,
          f.url,
          f.category,
          f.severity,
          f.title,
          f.description,
          f.evidence,
          f.resource_url,
          f.http_status,
          f.confidence,
          f.suggested_action,
          f.source_tool,
          DATETIME(f.detected_at, 'Asia/Kolkata') AS detected_datetime_ist,
          DATE(f.detected_at, 'Asia/Kolkata') AS detected_date_ist,
          TIME(f.detected_at, 'Asia/Kolkata') AS detected_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', f.detected_at, 'Asia/Kolkata') AS detected_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.findings` f
    """,
    "v_issue_register_ist": f"""
        SELECT
          i.issue_key,
          i.title,
          i.category,
          i.severity,
          i.first_seen_at,
          DATETIME(i.first_seen_at, 'Asia/Kolkata') AS first_seen_ist,
          DATE(i.first_seen_at, 'Asia/Kolkata') AS first_seen_date_ist,
          i.last_seen_at,
          DATETIME(i.last_seen_at, 'Asia/Kolkata') AS last_seen_ist,
          DATE(i.last_seen_at, 'Asia/Kolkata') AS last_seen_date_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', i.last_seen_at, 'Asia/Kolkata') AS last_seen_formatted_ist,
          i.occurrence_count,
          i.affected_urls,
          i.status,
          i.owner,
          i.recommended_action,
          i.last_verified_at,
          SAFE.DATETIME(SAFE_CAST(i.last_verified_at AS TIMESTAMP), 'Asia/Kolkata') AS last_verified_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.issue_register` i
    """,
    "v_url_inventory_ist": f"""
        SELECT
          u.url,
          u.page_type,
          u.priority,
          u.enabled,
          u.test_profile,
          u.owner,
          u.last_tested_at,
          DATETIME(u.last_tested_at, 'Asia/Kolkata') AS last_tested_ist,
          DATE(u.last_tested_at, 'Asia/Kolkata') AS last_tested_date_ist,
          TIME(u.last_tested_at, 'Asia/Kolkata') AS last_tested_time_ist,
          FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S IST', u.last_tested_at, 'Asia/Kolkata') AS last_tested_formatted_ist,
          'Asia/Kolkata' AS reporting_timezone,
          'IST' AS reporting_timezone_label
        FROM `{DATASET_REF}.url_inventory` u
    """
}


def deploy_views():
    client = bigquery.Client(project=PROJECT_ID)
    for view_name, query_sql in VIEWS.items():
        view_ref = f"{DATASET_REF}.{view_name}"
        ddl = f"CREATE OR REPLACE VIEW `{view_ref}` AS\n{query_sql}"
        logger.info(f"Deploying curated view via DDL: {view_ref}...")
        client.query(ddl).result()
        logger.info(f"Successfully deployed curated view: {view_ref}")


def deploy_raw_reporting_views():
    client = bigquery.Client(project=PROJECT_ID)
    for view_name, query_sql in RAW_REPORTING_VIEWS.items():
        view_ref = f"{DATASET_REF}.{view_name}"
        ddl = f"CREATE OR REPLACE VIEW `{view_ref}` AS\n{query_sql}"
        logger.info(f"Deploying raw reporting view via DDL: {view_ref}...")
        client.query(ddl).result()
        logger.info(f"Successfully deployed raw reporting view: {view_ref}")


if __name__ == "__main__":
    deploy_views()

