function onOpen() {
  var ui = SpreadsheetApp.getUi();
  ui.createMenu('Custom Scripts')
    .addItem('Convert Timesheet', 'promptUserForParams')
    .addToUi();
}

function promptUserForParams() {
  var ui = SpreadsheetApp.getUi();
  
  // Prompt the user for the range
  var rangeResponse = ui.prompt('Convert Timesheet', 'Please enter the range (e.g., A1:AL36):', ui.ButtonSet.OK_CANCEL);
  if (rangeResponse.getSelectedButton() == ui.Button.CANCEL) return;
  var range = rangeResponse.getResponseText();
  
  // Prompt the user for the source sheet name
  var sourceSheetResponse = ui.prompt('Convert Timesheet', 'Please enter the source sheet name:', ui.ButtonSet.OK_CANCEL);
  if (sourceSheetResponse.getSelectedButton() == ui.Button.CANCEL) return;
  var sourceSheetName = sourceSheetResponse.getResponseText();
  
  // Call the main function with the parameters provided by the user
  convertTimesheetToWorkdayLog(range, sourceSheetName);
}

function convertTimesheetToWorkdayLog(range, sourceSheetName) {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  
  // Get the source sheet
  var sheetA = ss.getSheetByName(sourceSheetName);
  if (!sheetA) {
    throw new Error('Source sheet not found.');
  }
  
  // Define dataA to get the data from the specified range in the source sheet
  var dataA = sheetA.getRange(range).getValues();
  
  // Prepare the data for export
  var outputData = [];
  
  // Updated header for output
  var headerB = ['User Name',
    'User Code',
    'Current Organization',
    'Current Organization Code',
    'Organization on Work Date',
    'Organization Code on Work Date',
    'Project Name',
    'Project Code',
    '開発手法',
    'PJ区分',
    'Work Date',
    'Actual Time',
    'Actual Time in Minutes',
    'Actual Cost',
    'Process Category Group',
    'Process Category',
    'Time Entry Category Group',
    'Time Entry Category',
    'Work Item Name',
    'item type',
    'Work Item Code'];
  
  outputData.push(headerB); // Add header to output data
  
  for (var i = 1; i < dataA.length; i++) {
    var userName = dataA[i][3]; // "Name" column
    var userCode = "UC-AI"; // Always "UC-AI"
    var currentOrg = ""; // Example value, replace with actual logic if needed
    var currentOrgCode = ""; // Example value, replace with actual logic if needed
    var orgOnWorkDate = ""; // Example value, replace with actual logic if needed
    var orgCodeOnWorkDate = ""; // Example value, replace with actual logic if needed
    var projectName = ""; // Example value, replace with actual logic if needed
    var projectCode = ""; // Example value, replace with actual logic if needed
    var devMethod = ""; // Example value, replace with actual logic if needed
    var projectType = ""; // Example value, replace with actual logic if needed
    var workItemCode = "WRK-AI"; // Set the work item code to "WRK-AI"
    
    for (var j = 4; j < dataA[i].length - 1; j++) { // Loop through date columns
      var workDate = dataA[0][j]; // Date in header row
      var value = dataA[i][j]; // Value in the timesheet
      
      // Get the day of the week (0 = Sunday, 1 = Monday, ..., 6 = Saturday)
      var dayOfWeek = new Date(workDate).getDay();
      
      // Skip weekends
      if (dayOfWeek === 0 || dayOfWeek === 6) {
        continue; // Skip this loop iteration
      }
      
      // Calculate actual_value
      var actual_value = 8 + value;
      
      // Skip if actual_value is 0
      if (actual_value === 0) {
        continue; // Skip this loop iteration
      }
      
      var actualTime = actual_value.toString(); // Convert to string for output
      var actualTimeMinutes = ""; // Convert hours to minutes
      var actualCost = ""; // Example value, replace with actual logic if needed
      var processCategoryGroup = ""; // Example value, replace with actual logic if needed
      var processCategory = ""; // Example value, replace with actual logic if needed
      var timeEntryCategoryGroup = ""; // Example value, replace with actual logic if needed
      var timeEntryCategory = ""; // Example value, replace with actual logic if needed
      var workItemName = ""; // Example value, replace with actual logic if needed
      var itemType = ""; // Example value, replace with actual logic if needed

      // Format Work Date as YYYY/MM/DD
      var formattedWorkDate = formatDate(workDate);

      // Add row to output data
      outputData.push([userName, userCode, currentOrg, currentOrgCode, orgOnWorkDate, orgCodeOnWorkDate, projectName, projectCode, devMethod, projectType, formattedWorkDate, actualTime, actualTimeMinutes, actualCost, processCategoryGroup, processCategory, timeEntryCategoryGroup, timeEntryCategory, workItemName, itemType, workItemCode]);
    }
  }
  
  // Create and download the Excel file
  exportToExcel(outputData, sourceSheetName + "_Result.xlsx");
  Logger.log("Conversion complete and file download initiated.");
}

function formatDate(date) {
  var d = new Date(date);
  var year = d.getFullYear();
  var month = ('0' + (d.getMonth() + 1)).slice(-2);
  var day = ('0' + d.getDate()).slice(-2);
  return year + '/' + month + '/' + day;
}

function exportToExcel(data, fileName) {
  // Convert array of arrays to CSV string format
  var csvContent = data.map(e => e.join(",")).join("\n");
  
  // Create a Blob with CSV content
  var blob = Utilities.newBlob(csvContent, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', fileName);
  
  // Encode the Blob content to base64 for download
  var base64Data = Utilities.base64Encode(blob.getBytes());
  var contentType = blob.getContentType();
  
  // Create an HTML page with a download link
  var html = '<html><body><a href="data:' + contentType + ';base64,' + base64Data + '" download="' + fileName + '">Download Excel File</a></body></html>';
  
  // Show the download link in a modal dialog
  var ui = HtmlService.createHtmlOutput(html).setWidth(300).setHeight(100);
  SpreadsheetApp.getUi().showModalDialog(ui, 'Download Excel File');
}