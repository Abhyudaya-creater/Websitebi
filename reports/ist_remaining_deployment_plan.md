# Deployment Plan: Remaining Website BI Reports & Connected Sources

**Date & Time**: 2026-10-15T14:42:00+05:30 (09:12:00 UTC)  
**Author**: Senior Analytics Engineer & Google Cloud BI Reliability Engineer  
**Workspace**: `D:\klaticrete\Websitebi`  
**GCP Project**: `martech-end-to-end-bi-project`  
**Dataset**: `martech-end-to-end-bi-project.klaticrete_website_bi`  

---

## 1. Status of All BigQuery Objects & Reporting Targets

| Target Report / Object | Source BigQuery Object | Object Status | In-Sheet Connector Status | Action Plan |
| :--- | :--- | :---: | :---: | :--- |
| **`v_test_runs_ist`** | `test_runs` (TABLE) | **DEPLOYED** | **Pending In-Sheet Switch** | Follow instructions to change Connected Sheet tab `gid=209684859` from table `test_runs` to view `v_test_runs_ist`. |
| **`v_website_health_command_center`** | `test_runs` (TABLE) | **DEPLOYED** | **Ready** | Curated view already deployed and verified live in BigQuery. Refresh sheet/dashboard to pull IST columns. |
| **`v_latest_website_health`** | `v_website_health_command_center` | **DEPLOYED** | **Ready** | Single-row scorecard grain verified live. Point scorecard cells to `test_timestamp_formatted_ist`. |
| **`v_issues_and_reliability`** | `issue_register` (TABLE) | **DEPLOYED** | **Ready** | Curated view already deployed and verified live. Point issue dashboard tabs to `v_issues_and_reliability`. |
| **`v_technical_diagnostics`** | `findings` (TABLE) | **DEPLOYED** | **Ready** | Curated view already deployed and verified live. Point technical diagnostics tabs to `v_technical_diagnostics`. |
| **`v_performance_intelligence`** | `findings` (TABLE) | **DEPLOYED** | **Ready** | Curated view already deployed and verified live. Point performance tabs to `v_performance_intelligence`. |
| **`v_url_coverage_trends`** | `url_inventory` (TABLE) | **DEPLOYED** | **Ready** | Curated view already deployed and verified live. Point coverage tabs to `v_url_coverage_trends`. |
| **`v_findings_ist`** | `findings` (TABLE) | **PREPARED** | **Unverified (Audit Only)** | Keep on standby. Only deploy if a user specifically connects a raw `Findings` tab that rejects joined columns. |
| **`v_issue_register_ist`** | `issue_register` (TABLE) | **PREPARED** | **Unverified (Audit Only)** | Keep on standby. Only deploy if a user connects a raw `Issue_Register` tab requiring strict unjoined schema. |
| **`v_url_inventory_ist`** | `url_inventory` (TABLE) | **PREPARED** | **Unverified (Audit Only)** | Keep on standby. Prefer `v_url_coverage_trends` for all URL coverage reporting. |

---

## 2. Recommended Next Implementation Steps

### Step 1 (Immediate Zero-Risk Action — User Performed)
Switch the Connected Sheet data source on tab `gid=209684859` in spreadsheet [`https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/`](https://docs.google.com/spreadsheets/d/<CONNECTED_SHEET_ID>/):
1. In Google Sheets, open tab `test_runs` (`gid=209684859`).
2. Click **Connection settings** (database icon at bottom-left).
3. Change the data source from `test_runs` (TABLE) to **`v_test_runs_ist`** (VIEW).
4. Click **Connect / Refresh**.
5. Columns A through N remain unchanged; columns O through T cleanly append the new IST fields.

### Step 2 (Optional Deployment — Awaiting User Approval)
If you have additional Connected Sheet tabs in your spreadsheet that connect directly to raw tables `findings`, `issue_register`, or `url_inventory`:
- We recommend connecting them directly to the already-deployed curated views:
  - Connect Findings tab to **`v_technical_diagnostics`**.
  - Connect Issue Register tab to **`v_issues_and_reliability`**.
  - Connect URL Inventory tab to **`v_url_coverage_trends`**.
- If any tab specifically requires the un-joined, raw-table schema without additional columns, we can deploy the prepared views (`v_findings_ist`, `v_issue_register_ist`, `v_url_inventory_ist`) via [`src/create_bq_views.py`](file:///d:/klaticrete/Websitebi/src/create_bq_views.py#L251-L318) upon your approval.

---

## 3. Strict Safety Protocol
- **No Deployments Executed During this Phase**: In compliance with the safety boundary, no additional views were deployed, and no existing tables or views were modified.
- **Data Integrity**: Underlying tables `test_runs`, `findings`, `issue_register`, and `url_inventory` remain 100% read-only and unmutated.
- **Infrastructure Unaltered**: Cloud Scheduler `klaticrete-bi-scheduled-audit` (cadence `0 */6 * * *`), Cloud Run Job `klaticrete-diagnostic-job`, billing budgets, and IAM bindings remain untouched.
