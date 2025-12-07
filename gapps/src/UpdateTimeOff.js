function doPost(e) {
    var output = ContentService.createTextOutput();
    output.setMimeType(ContentService.MimeType.JSON);

    try {
        var raw = e.postData.contents;
        var payload = JSON.parse(raw);

        // 1. Validate Secret
        var scriptProperties = PropertiesService.getScriptProperties();
        var secret = scriptProperties.getProperty('GAS_SECRET') || "default-secret";

        // Allow loose check during dev if needed, but safer to enforce
        if (payload.secret && payload.secret !== secret) {
            output.setContent(JSON.stringify({ status: "error", message: "Invalid secret" }));
            return output;
        }

        // 2. Process Action
        if (payload.action === 'upsert') {
            syncRequest(payload.data);
            output.setContent(JSON.stringify({ status: "success" }));
        } else {
            output.setContent(JSON.stringify({ status: "error", message: "Unknown action" }));
        }

    } catch (error) {
        output.setContent(JSON.stringify({ status: "error", message: error.toString() }));
    }

    return output;
}

function syncRequest(data) {
    var ss = SpreadsheetApp.getActiveSpreadsheet();

    // 1. Get User Name from Mapping Sheet
    var mapSheet = ss.getSheetByName("Define category");
    if (!mapSheet) throw new Error("Sheet 'Define category' not found. Please create it with Col A=SlackID, Col B=FullName");

    var mapData = mapSheet.getRange(1, 8, mapSheet.getLastRow(), 3).getValues(); // Col H=FullName, Col I=ShortName (not used here), Col J=SlackID
    var userName = null;
    // Assuming Row 1 is header
    for (var i = 1; i < mapData.length; i++) {
        if (mapData[i][2] == data.created_by) {
            userName = mapData[i][0];
            break;
        }
    }

    if (!userName) throw new Error("User mapping not found for Slack ID: " + data.created_by);

    // 2. Determine Target Sheet (Forecast Month Year)
    var dateParts = data.start_date.split("-");
    var dateObj = new Date(dateParts[0], dateParts[1] - 1, dateParts[2]);

    var months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
    var monthName = months[dateObj.getMonth()];
    var year = dateObj.getFullYear();

    var sheetName1 = "Forecast " + monthName + " " + year;
    var sheetName2 = monthName + " " + year;

    var targetSheet = ss.getSheetByName(sheetName1);
    if (!targetSheet) targetSheet = ss.getSheetByName(sheetName2);

    if (!targetSheet) throw new Error("Target sheet not found. Checked: " + sheetName1 + ", " + sheetName2);

    // 3. Find User Row (Column D -> Index 3)
    var lastRow = targetSheet.getLastRow();
    // Get Column D (Index 4)
    var nameValues = targetSheet.getRange(1, 4, lastRow, 1).getValues();
    var userRowIndex = -1;

    for (var r = 0; r < nameValues.length; r++) {
        if (nameValues[r][0] == userName) {
            userRowIndex = r + 1; // 1-based logic
            break;
        }
    }

    if (userRowIndex == -1) throw new Error("User '" + userName + "' not found in Column D of sheet " + targetSheet.getName());

    // 4. Find Date Columns (Row 2)
    var lastCol = targetSheet.getLastColumn();
    var dateRowValues = targetSheet.getRange(2, 1, 1, lastCol).getValues()[0];

    var startDate = new Date(dateParts[0], dateParts[1] - 1, dateParts[2]);
    var endParts = data.end_date.split("-");
    var endDate = new Date(endParts[0], endParts[1] - 1, endParts[2]);

    // Iterate through request range
    for (var d = new Date(startDate); d <= endDate; d.setDate(d.getDate() + 1)) {
        var day = d.getDay();
        if (day == 0 || day == 6) {
            throw new Error("Cannot update weekends: " + d.toDateString() + " is a " + (day == 0 ? "Sunday" : "Saturday"));
        }

        // Find matching column
        var colIndex = -1;
        for (var c = 0; c < dateRowValues.length; c++) {
            var cellVal = dateRowValues[c];
            if (cellVal instanceof Date) {
                if (isSameDate(cellVal, d)) {
                    colIndex = c + 1; // 1-based
                    break;
                }
            }
        }

        if (colIndex > -1) {
            updateCell(targetSheet, userRowIndex, colIndex, data);
        }
    }
}

function isSameDate(d1, d2) {
    return d1.getDate() == d2.getDate() &&
        d1.getMonth() == d2.getMonth() &&
        d1.getFullYear() == d2.getFullYear();
}

function updateCell(sheet, row, col, data) {
    var cell = sheet.getRange(row, col);

    if (data.type == "wfh") {
        // Dark green background for WFH
        cell.setBackground("#274e13");
    } else if (data.type == "leave") {
        // Determine negative value
        var val = -8;

        if (data.meta_data && data.meta_data.leave_type == "hours" && data.meta_data.times) {
            var duration = calculateDuration(data.meta_data.times.start, data.meta_data.times.end);
            val = -1 * duration;
        } else if (data.meta_data && (data.meta_data.leave_type == "morning" || data.meta_data.leave_type == "afternoon")) {
            val = -4;
        }

        cell.setValue(val);
    }
}

function calculateDuration(startStr, endStr) {
    if (!startStr || !endStr) return 0;
    var s = startStr.split(":").map(Number);
    var e = endStr.split(":").map(Number);
    var startH = s[0] + s[1] / 60;
    var endH = e[0] + e[1] / 60;
    return Math.max(0, endH - startH);
}
