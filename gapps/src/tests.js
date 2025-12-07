/**
 * This file is for "local-like" testing.
 * Since we cannot run SpreadsheetApp locally, we verify logic by:
 * 1. Pushing this file to GAS.
 * 2. Running test functions manually in the GAS Editor.
 */

// ==================== INITIALIZATION ====================

/**
 * Initialize the sheet for testing by clearing test slots and removing colors
 * @param {string} userName - The user name to clear (from Column D)
 * @param {string} sheetName - The sheet name (e.g., "Forecast December 2025")
 * @param {string} startDate - Start date in format "2025-12-15"
 * @param {string} endDate - End date in format "2025-12-16"
 */
function initTestSlot(userName, sheetName, startDate, endDate) {
    var ss = SpreadsheetApp.getActiveSpreadsheet();
    var sheet = ss.getSheetByName(sheetName);
    
    if (!sheet) {
        throw new Error("Sheet not found: " + sheetName);
    }
    
    // Find user row
    var lastRow = sheet.getLastRow();
    var nameValues = sheet.getRange(1, 4, lastRow, 1).getValues();
    var userRowIndex = -1;
    
    for (var r = 0; r < nameValues.length; r++) {
        if (nameValues[r][0] == userName) {
            userRowIndex = r + 1;
            break;
        }
    }
    
    if (userRowIndex == -1) {
        throw new Error("User not found: " + userName);
    }
    
    // Get date row (Row 2)
    var lastCol = sheet.getLastColumn();
    var dateRowValues = sheet.getRange(2, 1, 1, lastCol).getValues()[0];
    
    // Parse dates
    var dateParts = startDate.split("-");
    var start = new Date(dateParts[0], dateParts[1] - 1, dateParts[2]);
    var endParts = endDate.split("-");
    var end = new Date(endParts[0], endParts[1] - 1, endParts[2]);
    
    console.log("Clearing slots for " + userName + " from " + startDate + " to " + endDate);
    
    // Clear each date in range
    for (var d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
        var day = d.getDay();
        if (day == 0 || day == 6) continue; // Skip weekends
        
        // Find column
        var colIndex = -1;
        for (var c = 0; c < dateRowValues.length; c++) {
            var cellVal = dateRowValues[c];
            if (cellVal instanceof Date) {
                if (isSameDate(cellVal, d)) {
                    colIndex = c + 1;
                    break;
                }
            }
        }
        
        if (colIndex > -1) {
            var cell = sheet.getRange(userRowIndex, colIndex);
            cell.clearContent();
            cell.setBackground(null); // Remove color
            console.log("  Cleared: Row " + userRowIndex + ", Col " + colIndex);
        }
    }
    
    console.log("Init complete!");
}

// ==================== VERIFICATION ====================

/**
 * Verify cell values and colors after update
 * @param {string} userName - The user name to verify
 * @param {string} sheetName - The sheet name
 * @param {string} date - Date to verify in format "2025-12-15"
 * @param {string} expectedType - "leave" or "wfh"
 * @param {number} expectedValue - Expected cell value (negative for leave, 0 for wfh)
 * @param {string} expectedColor - Expected background color (null, "#00ff00", etc.)
 */
function verifyCellUpdate(userName, sheetName, date, expectedType, expectedValue, expectedColor) {
    var ss = SpreadsheetApp.getActiveSpreadsheet();
    var sheet = ss.getSheetByName(sheetName);
    
    if (!sheet) {
        throw new Error("Sheet not found: " + sheetName);
    }
    
    // Find user row
    var lastRow = sheet.getLastRow();
    var nameValues = sheet.getRange(1, 4, lastRow, 1).getValues();
    var userRowIndex = -1;
    
    for (var r = 0; r < nameValues.length; r++) {
        if (nameValues[r][0] == userName) {
            userRowIndex = r + 1;
            break;
        }
    }
    
    if (userRowIndex == -1) {
        throw new Error("User not found: " + userName);
    }
    
    // Find date column
    var lastCol = sheet.getLastColumn();
    var dateRowValues = sheet.getRange(2, 1, 1, lastCol).getValues()[0];
    
    var dateParts = date.split("-");
    var targetDate = new Date(dateParts[0], dateParts[1] - 1, dateParts[2]);
    
    var colIndex = -1;
    for (var c = 0; c < dateRowValues.length; c++) {
        var cellVal = dateRowValues[c];
        if (cellVal instanceof Date) {
            if (isSameDate(cellVal, targetDate)) {
                colIndex = c + 1;
                break;
            }
        }
    }
    
    if (colIndex == -1) {
        throw new Error("Date not found in sheet: " + date);
    }
    
    // Get cell
    var cell = sheet.getRange(userRowIndex, colIndex);
    var actualValue = cell.getValue();
    var actualColor = cell.getBackground();
    
    console.log("Verification for " + date + ":");
    console.log("  Expected Type: " + expectedType);
    console.log("  Expected Value: " + expectedValue);
    console.log("  Actual Value: " + actualValue);
    console.log("  Expected Color: " + (expectedColor || "none"));
    console.log("  Actual Color: " + actualColor);
    
    // Verify
    var errors = [];
    
    if (expectedValue !== null && actualValue !== expectedValue) {
        errors.push("Value mismatch: expected " + expectedValue + ", got " + actualValue);
    }
    
    if (expectedColor !== null) {
        if (actualColor.toLowerCase() !== expectedColor.toLowerCase()) {
            errors.push("Color mismatch: expected " + expectedColor + ", got " + actualColor);
        }
    }
    
    if (errors.length > 0) {
        throw new Error("Verification failed:\n" + errors.join("\n"));
    }
    
    console.log("✓ Verification passed!");
    return true;
}

// ==================== TEST CASES ====================

function testLeaveFullDay() {
    var slackId = "U0944QQVD9B";
    var userName = "Phuong Tan Thanh"; // Update with actual name from your sheet
    var sheetName = "Forecast December 2025";
    var startDate = "2025-12-15";
    var endDate = "2025-12-16";
    
    console.log("=== TEST: Leave Full Day ===");
    
    // 1. Init
    initTestSlot(userName, sheetName, startDate, endDate);
    
    // 2. Sync
    var mockData = {
        created_by: slackId,
        start_date: startDate,
        end_date: endDate,
        type: "leave",
        total_days: 2,
        reason: "Test Full Day Leave",
        meta_data: {
            leave_type: "full_day"
        }
    };
    
    syncRequest(mockData);
    console.log("Sync completed");
    
    // 3. Verify
    verifyCellUpdate(userName, sheetName, "2025-12-15", "leave", -8, null);
    verifyCellUpdate(userName, sheetName, "2025-12-16", "leave", -8, null);
    
    console.log("=== TEST PASSED ===\n");
}

function testLeaveHalfDay() {
    var slackId = "U0944QQVD9B";
    var userName = "Phuong Tan Thanh";
    var sheetName = "Forecast December 2025";
    var startDate = "2025-12-17";
    var endDate = "2025-12-17";
    
    console.log("=== TEST: Leave Half Day (Morning) ===");
    
    // 1. Init
    initTestSlot(userName, sheetName, startDate, endDate);
    
    // 2. Sync
    var mockData = {
        created_by: slackId,
        start_date: startDate,
        end_date: endDate,
        type: "leave",
        total_days: 0.5,
        reason: "Test Half Day Leave",
        meta_data: {
            leave_type: "morning"
        }
    };
    
    syncRequest(mockData);
    console.log("Sync completed");
    
    // 3. Verify
    verifyCellUpdate(userName, sheetName, "2025-12-17", "leave", -4, null);
    
    console.log("=== TEST PASSED ===\n");
}

function testLeaveHours() {
    var slackId = "U0944QQVD9B";
    var userName = "Phuong Tan Thanh";
    var sheetName = "Forecast December 2025";
    var startDate = "2025-12-18";
    var endDate = "2025-12-18";
    
    console.log("=== TEST: Leave Hours ===");
    
    // 1. Init
    initTestSlot(userName, sheetName, startDate, endDate);
    
    // 2. Sync - 2.5 hours (08:00 to 10:30)
    var mockData = {
        created_by: slackId,
        start_date: startDate,
        end_date: endDate,
        type: "leave",
        total_days: 0.3125, // 2.5/8
        reason: "Test Hours Leave",
        meta_data: {
            leave_type: "hours",
            times: {
                start: "08:00",
                end: "10:30"
            }
        }
    };
    
    syncRequest(mockData);
    console.log("Sync completed");
    
    // 3. Verify
    verifyCellUpdate(userName, sheetName, "2025-12-18", "leave", -2.5, null);
    
    console.log("=== TEST PASSED ===\n");
}

function testWFH() {
    var slackId = "U0944QQVD9B";
    var userName = "Phuong Tan Thanh";
    var sheetName = "Forecast December 2025";
    var startDate = "2025-12-18";
    var endDate = "2025-12-19";
    
    console.log("=== TEST: Work From Home ===");
    
    // 1. Init
    initTestSlot(userName, sheetName, startDate, endDate);
    
    // 2. Sync
    var mockData = {
        created_by: slackId,
        start_date: startDate,
        end_date: endDate,
        type: "wfh",
        total_days: 2,
        reason: "Test WFH"
    };
    
    syncRequest(mockData);
    console.log("Sync completed");
    
    // 3. Verify
    verifyCellUpdate(userName, sheetName, "2025-12-18", "wfh", "", "#274e13");
    verifyCellUpdate(userName, sheetName, "2025-12-19", "wfh", "", "#274e13");
    
    console.log("=== TEST PASSED ===\n");
}

// ==================== RUN ALL TESTS ====================

function runAllTests() {
    console.log("\n==================== STARTING ALL TESTS ====================\n");
    
    try {
        testLeaveFullDay();
        testLeaveHalfDay();
        testLeaveHours();
        testWFH();
        
        console.log("\n==================== ALL TESTS PASSED ====================\n");
    } catch (e) {
        console.error("\n==================== TEST FAILED ====================");
        console.error(e.toString());
        console.error("Stack: " + e.stack);
    }
}

// ==================== HELPER FUNCTIONS ====================

function testCalculateDuration() {
    var d = calculateDuration("08:00", "10:30");
    console.log("08:00 - 10:30 duration: " + d); // Should be 2.5

    if (d !== 2.5) throw new Error("Duration math incorrect");
}
