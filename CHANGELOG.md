# Changelog

## [1.0.4] - 2026-01-01

### Added

- Initial rewrite to FastAPI + DynamoDB architecture.
- Docker support with `uv`.
- Quick Create command `/dayoff [args]`.
- DynamoDB Schema with `GSI_UserDate`.
- Google Sheets Sync via Python (`gspread`), replacing Apps Script.
- **Database Connection Check**: Added automatic DynamoDB connection test on application startup with configurable timeout (default 10 seconds). Application will exit immediately if connection fails.
- **Slash Commands**: Added `/offy help` command to display usage instructions.
- **Slash Commands**: Added support for concise `DDMMYY` date format (e.g., `251225`) and ranges (`251225-261225`).

### Fixed

- **Sheets Sync**: Fixed issue where leave requests crossing month boundaries (e.g., Dec 29 - Jan 02) failed to sync to the second month's sheet. Now requests are split by month and synced to respective sheets.
- **Static Files**: Fixed `ImportError` by correcting the static files mount directory in `app/main.py`.
- **Testing**: Fixed integration tests and rewrote legacy unit tests for Admin Check-in analysis.
- **Sheets Sync**: Fixed regression where requests were being synced to Sheets immediately upon creation (Pending status).

### Changed

- **Slash Commands**: Removed support for `YYYY-MM-DD` date format in favor of `DDMMYY`.
- **Sheets Sync**: Synchronization to Google Sheets now occurs only upon **Manager Approval**, ensuring only approved requests are logged.
- **UI**: Redesigned Admin Dashboard, User Management, and Check-in Analysis pages with a modern, responsive layout using Tailwind CSS.


- **Testing**: Standardized test suite to use `pytest`.
- **Testing**: Reorganized tests into `tests/unit` and `tests/integration` directories.
- **Testing**: Added `tests/README.md` documentation.
- **Configuration**: Added `DATABASE_CONNECTION_TIMEOUT` setting in `core/config.py` to configure database connection test timeout.
