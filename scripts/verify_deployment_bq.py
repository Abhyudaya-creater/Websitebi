from google.cloud import bigquery

def main():
    client = bigquery.Client(project="martech-end-to-end-bi-project")

    # 1. Query v_test_runs_ist for latest run
    query_ist = """
    SELECT *
    FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_test_runs_ist`
    ORDER BY test_timestamp DESC
    LIMIT 1
    """
    results = list(client.query(query_ist).result())
    print("=== v_test_runs_ist Latest Runs ===")
    for row in results:
        print(dict(row))

    # 2. Check row counts in raw tables
    dataset_id = "klaticrete_website_bi"
    tables = ["test_runs", "findings", "issue_register", "url_inventory"]
    print("\n=== Raw Table Row Counts ===")
    for t in tables:
        table = client.get_table(f"martech-end-to-end-bi-project.{dataset_id}.{t}")
        print(f" - {t}: {table.num_rows} rows")

    # 3. Check v_website_health_command_center
    query_cc = """
    SELECT *
    FROM `martech-end-to-end-bi-project.klaticrete_website_bi.v_website_health_command_center`
    LIMIT 1
    """
    cc_results = list(client.query(query_cc).result())
    print("\n=== v_website_health_command_center ===")
    for row in cc_results:
        print(dict(row))

    # 4. Check findings for latest run
    query_findings = """
    SELECT *
    FROM `martech-end-to-end-bi-project.klaticrete_website_bi.findings`
    WHERE test_run_id = 'diag_live_pw_20261016_060701'
    """
    f_results = list(client.query(query_findings).result())
    print("\n=== Findings for latest run diag_live_pw_20261016_060701 ===")
    print(f"Total findings for this run: {len(f_results)}")
    for row in f_results:
        print(dict(row))
    f_results = list(client.query(query_findings).result())
    print("\n=== Findings for latest run diag_live_pw_20261016_060701 ===")
    for row in f_results:
        print(dict(row))

if __name__ == "__main__":
    main()
