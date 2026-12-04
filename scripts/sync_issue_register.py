"""Sync issue_register table from findings and existing registry."""
from google.cloud import bigquery
from src.bigquery_writer import BigQueryWriter

def sync():
    writer = BigQueryWriter()
    registry = writer.fetch_existing_issue_registry()
    issues = registry.get_all_issues()
    print(f"Loaded {len(issues)} issues from registry & findings:")
    for i in issues:
        print(f"  [{i.severity.upper():8}] {i.issue_key}: {i.title} (seen: {i.last_seen_at}, count: {i.occurrence_count})")
    
    # Save back to BigQuery issue_register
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
        for i in issues
    ]
    
    client = bigquery.Client(project=writer.project_id)
    job_config = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
    job = client.load_table_from_json(issue_dicts, f"{writer.dataset_ref}.issue_register", job_config=job_config)
    job.result()
    print(f"Successfully synced {len(issue_dicts)} issues into {writer.dataset_ref}.issue_register!")

if __name__ == "__main__":
    sync()
