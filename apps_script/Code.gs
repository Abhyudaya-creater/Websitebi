/**
 * Klaticrete Live Website BI — Google Apps Script Webhook
 * 
 * Secure Web App endpoint to ingest diagnostic test runs, findings, and issues
 * directly into the 4 tabs of the Google Sheet without requiring GCP OAuth consent screens
 * or service account JSON key files.
 */

// Optional: Set a secret token to protect your endpoint (or leave empty to allow any caller)
var AUTH_TOKEN = "";

function doPost(e) {
  try {
    if (!e || !e.postData || !e.postData.contents) {
      return jsonResponse({ status: "ERROR", message: "No post data received" }, 400);
    }

    var data = JSON.parse(e.postData.contents);

    // Verify token if configured
    if (AUTH_TOKEN && data.token !== AUTH_TOKEN) {
      return jsonResponse({ status: "ERROR", message: "Unauthorized token" }, 401);
    }

    var action = data.action || "ingest";
    var ss = SpreadsheetApp.getActiveSpreadsheet();

    if (action === "ping") {
      return jsonResponse({
        status: "OK",
        spreadsheet_name: ss.getName(),
        spreadsheet_id: ss.getId(),
        sheets: ss.getSheets().map(function(s) { return s.getName(); })
      });
    }

    if (action === "setup") {
      setupTabs(ss);
      return jsonResponse({ status: "SETUP_COMPLETED" });
    }

    if (action === "fetch_test_run_ids") {
      var sheet = ss.getSheetByName("Test_Runs");
      var ids = [];
      if (sheet && sheet.getLastRow() > 1) {
        var values = sheet.getRange(2, 1, sheet.getLastRow() - 1, 1).getValues();
        for (var i = 0; i < values.length; i++) {
          if (values[i][0]) ids.push(String(values[i][0]).trim());
        }
      }
      return jsonResponse({ status: "OK", test_run_ids: ids });
    }

    if (action === "read_tab") {
      var tabName = data.tab || "Test_Runs";
      var targetSheet = ss.getSheetByName(tabName);
      if (!targetSheet) {
        return jsonResponse({ status: "ERROR", message: "Tab not found: " + tabName }, 404);
      }
      var numRows = targetSheet.getLastRow();
      var numCols = targetSheet.getLastColumn();
      var rows = (numRows > 0 && numCols > 0) ? targetSheet.getRange(1, 1, numRows, numCols).getValues() : [];
      return jsonResponse({ status: "OK", tab: tabName, row_count: numRows, rows: rows });
    }

    if (action === "ingest") {
      return handleIngest(ss, data);
    }

    return jsonResponse({ status: "ERROR", message: "Unknown action: " + action }, 400);

  } catch (err) {
    return jsonResponse({ status: "ERROR", message: err.toString() }, 500);
  }
}

function doGet(e) {
  return HtmlService.createHtmlOutput(
    "<h3>Klaticrete Live Website BI — Apps Script Webhook Active</h3>" +
    "<p>Send HTTP POST JSON requests with action: 'ping', 'setup', 'ingest', or 'read_tab'.</p>"
  );
}

function handleIngest(ss, data) {
  setupTabs(ss); // Ensure tabs & headers exist

  var testRunSheet = ss.getSheetByName("Test_Runs");
  var findingsSheet = ss.getSheetByName("Findings");
  var issueSheet = ss.getSheetByName("Issue_Register");

  var testRunRow = data.test_run_row; // Array of 14 elements
  var findingsRows = data.findings_rows || []; // Array of arrays (15 elements each)
  var issueRows = data.issue_rows || []; // Array of arrays (12 elements each)

  if (!testRunRow || testRunRow.length === 0) {
    return jsonResponse({ status: "ERROR", message: "Missing test_run_row" }, 400);
  }

  var testRunId = String(testRunRow[0]).trim();

  // Check idempotency in Test_Runs tab
  var lastRow = testRunSheet.getLastRow();
  if (lastRow > 1) {
    var existingIds = testRunSheet.getRange(2, 1, lastRow - 1, 1).getValues();
    for (var i = 0; i < existingIds.length; i++) {
      if (String(existingIds[i][0]).trim() === testRunId) {
        return jsonResponse({
          status: "SKIPPED_DUPLICATE",
          test_run_id: testRunId,
          test_runs_written: 0,
          findings_written: 0,
          issues_updated: 0,
          message: "test_run_id already exists in Test_Runs tab."
        });
      }
    }
  }

  // 1. Append to Test_Runs
  testRunSheet.appendRow(testRunRow);

  // 2. Append to Findings
  if (findingsRows.length > 0) {
    var startRow = findingsSheet.getLastRow() + 1;
    findingsSheet.getRange(startRow, 1, findingsRows.length, findingsRows[0].length).setValues(findingsRows);
  }

  // 3. Overwrite Issue_Register rows from row 2 onwards to maintain updated counts
  if (issueRows.length > 0) {
    var currentIssueRows = issueSheet.getLastRow();
    if (currentIssueRows > 1) {
      issueSheet.getRange(2, 1, currentIssueRows - 1, issueSheet.getLastColumn()).clearContent();
    }
    issueSheet.getRange(2, 1, issueRows.length, issueRows[0].length).setValues(issueRows);
  }

  return jsonResponse({
    status: "INGESTED",
    test_run_id: testRunId,
    test_runs_written: 1,
    findings_written: findingsRows.length,
    issues_updated: issueRows.length
  });
}

function setupTabs(ss) {
  var schema = [
    {
      name: "Test_Runs",
      headers: [
        "test_run_id", "test_timestamp", "tested_url", "final_url", "page_title",
        "browser_version", "viewport_width", "viewport_height", "device_profile",
        "run_status", "duration_ms", "console_error_count", "failed_request_count", "report_version"
      ]
    },
    {
      name: "Findings",
      headers: [
        "finding_id", "test_run_id", "issue_key", "detected_at", "url", "category",
        "severity", "title", "description", "evidence", "resource_url", "http_status",
        "confidence", "suggested_action", "source_tool"
      ]
    },
    {
      name: "Issue_Register",
      headers: [
        "issue_key", "title", "category", "severity", "first_seen_at", "last_seen_at",
        "occurrence_count", "affected_urls", "status", "owner", "recommended_action", "last_verified_at"
      ]
    },
    {
      name: "URL_Inventory",
      headers: [
        "url", "page_type", "priority", "enabled", "test_profile", "owner", "last_tested_at"
      ],
      defaultRow: [
        "https://myklaticrete.com/", "homepage", "P0", "TRUE", "desktop", "WebOps", ""
      ]
    }
  ];

  for (var i = 0; i < schema.length; i++) {
    var tabInfo = schema[i];
    var sheet = ss.getSheetByName(tabInfo.name);
    if (!sheet) {
      sheet = ss.insertSheet(tabInfo.name);
    }
    // Write headers if row 1 is empty
    if (sheet.getLastRow() === 0) {
      sheet.appendRow(tabInfo.headers);
      sheet.setFrozenRows(1);
      sheet.getRange(1, 1, 1, tabInfo.headers.length).setFontWeight("bold");
      if (tabInfo.defaultRow) {
        sheet.appendRow(tabInfo.defaultRow);
      }
    }
  }

  // Remove default 'Sheet1' if it is empty and other sheets exist
  var defaultSheet = ss.getSheetByName("Sheet1");
  if (defaultSheet && ss.getSheets().length > 1 && defaultSheet.getLastRow() === 0) {
    try { ss.deleteSheet(defaultSheet); } catch (e) {}
  }
}

function jsonResponse(obj, statusCode) {
  var output = ContentService.createTextOutput(JSON.stringify(obj));
  output.setMimeType(ContentService.MimeType.JSON);
  return output;
}
