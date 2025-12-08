# Slack App Descriptions

Use these descriptions when configuring your App in the Slack Developer Console (Basic Information > Display Information).

## Short Description (Max 140 chars)
Manage Leave and WFH requests directly in Slack. Type `/dayoff` to get started.

## Long Description (Max 4000 chars)
Dayoffy simplifies your time-off management by bringing the entire process into Slack. Whether you need a vacation day or a work-from-home day, you can submit requests in seconds and get notified instantly upon approval.

**Key Features:**
*   **Easy Interface**: Type `/dayoff` to open an interactive form for your requests.
*   **Smart Validation**: Automatically checks for weekends, ensuring your leave request counts only working days. Prevents selection of past dates and enforces working hours (08:00 - 17:00).
*   **Instant Approvals**: Managers receive direct messages to approve or reject requests with a single click.
*   **Work From Home**: Dedicated logic for WFH requests, automatically excluding default WFH days (Mondays & Fridays) from your quota.

**How to Use:**
1.  **Open Request Form (Recommended)**:
    Type `/dayoff` and press Enter. This opens a modal where you can select dates, partial days, or custom hours with full validation.

2.  **Quick Command**:
    For simple, full-day requests, use the quick format:
    *   `/dayoff leave tomorrow [reason]`
    *   `/dayoff wfh 2024-12-25 [reason]`
