/**
 * Counts the number of cells within a range that have a specific background color.
 *
 * @param {string} rangeStr The range to count (e.g., "A2:A10").
 * @param {string} colorRef The cell address whose background color will be used (e.g., "B1").
 * @return {number} The count of cells with the matching background color.
 * @customfunction
 */
function COUNTCOLOR(rangeStr, colorRef) {
  var sheet = SpreadsheetApp.getActiveSheet();
  var range = sheet.getRange(rangeStr);
  var targetColor = sheet.getRange(colorRef).getBackground();

  var backgrounds = range.getBackgrounds();

  var count = 0;
  for (var i = 0; i < backgrounds.length; i++) {
    for (var j = 0; j < backgrounds[0].length; j++) {
      if (backgrounds[i][j] === targetColor) {
        count++;
      }
    }
  }
  return count;
}