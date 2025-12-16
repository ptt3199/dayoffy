# Changelog

## [Unreleased]

### Added

- Initial rewrite to FastAPI + DynamoDB architecture.
- Docker support with `uv`.
- Quick Create command `/dayoff [args]`.
- DynamoDB Schema with `GSI_UserDate`.
- Google Sheets Sync via Python (`gspread`), replacing Apps Script.

### Fixed

- **Sheets Sync**: Fixed issue where leave requests crossing month boundaries (e.g., Dec 29 - Jan 02) failed to sync to the second month's sheet. Now requests are split by month and synced to respective sheets.

### Changed

- **Testing**: Standardized test suite to use `pytest`.
- **Testing**: Reorganized tests into `tests/unit` and `tests/integration` directories.
- **Testing**: Added `tests/README.md` documentation.
