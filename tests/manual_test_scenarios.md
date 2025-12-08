# Manual Test Scenarios

Please use these scenarios to verify the validation logic in Slack.

## Scenario 1: Past Date Validation
1. Open the "New Request" modal.
2. Select **Type**: Leave or WFH.
3. Select a **Start Date** in the past (e.g., yesterday).
4. Click **Submit**.
5. **Expected Result**: Modal should NOT close. An error message "Date cannot be in the past" should appear under the Start Date field.

## Scenario 2: End Date before Start Date
1. Open the "New Request" modal.
2. Select **Start Date**: Tomorrow.
3. Select **End Date**: Today (or any day before Tomorrow).
4. Click **Submit**.
5. **Expected Result**: Modal should NOT close. An error "End date must be after start date" should appear.

## Scenario 3: Weekend Exclusion (Leave)
1. Open "New Request" -> **Type**: Leave.
2. Select **Start Date**: A Friday.
3. Select **End Date**: The following Monday.
4. Reason: "Weekend test".
5. Click **Submit**.
6. **Expected Result**: Request created.
    - Check the notification message.
    - **Total Days** should be **2.0** (Friday + Monday). Saturday and Sunday are excluded.

## Scenario 4: WFH Exclusion (Mon/Fri)
1. Open "New Request" -> **Type**: WFH.
2. Select **Start Date**: A Monday.
3. Select **End Date**: The following Friday.
4. Reason: "WFH test".
5. Click **Submit**.
6. **Expected Result**: Request created.
    - Check the notification message.
    - **Total Days** should be **3.0** (Tuesday, Wednesday, Thursday). Monday and Friday are excluded (val = 0).

## Scenario 5: Time Range Validation
1. Open "New Request" -> **Type**: Leave.
2. Select **Leave Type**: Custom Hours (if available/implemented in UI selection, otherwise skip).
3. If "Custom" is selected, input **Start Time**: 07:00 (Invalid).
4. Click **Submit**.
5. **Expected Result**: Error "Time must be within working hours (08:00 - 17:00)".
6. Input **Start Time**: 09:00, **End Time**: 08:00.
7. Click **Submit**.
8. **Expected Result**: Error "End time must be after start time".

## Scenario 6: Valid Time Range
1. Open "New Request" -> **Type**: Leave.
2. Select **Leave Type**: Custom Hours.
3. Input **Start Time**: 09:00, **End Time**: 11:00.
4. Click **Submit**.
5. **Expected Result**: Request created.
    - **Total Days** should be **0.0** (since < 4 hours).
    - If 4+ hours (e.g., 08:00 to 12:00), Total Days should be **0.5**.
