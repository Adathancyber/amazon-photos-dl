# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-07

### Fixed
- Sign-in was never detected after you signed in, so the tool appeared to do nothing. The wait loop used `time.sleep`, which stopped Playwright from receiving navigation events. It now uses Playwright's own wait.

### Added
- Press **Enter** in Terminal to continue once your photos are visible. This is a fallback for when automatic detection misses an unusual Amazon page.
- A `Still waiting for sign-in…` status line every 20 seconds, showing the page the browser is on.
- A folder ownership guard: a download folder is tied to one Amazon account, and another account can't write into it (exit code 3).
- The default download location is now `~/Downloads/Amazon Photos`.
- `install.sh` always does a clean reinstall and clears the macOS quarantine flag.

### Changed
- The tool is now single-account: whoever runs it signs in with their own login, on every run. Saved sessions were removed.

## [1.0.0] - 2026-12-07

### Added
- Initial release: browser-based sign-in, a full library download, `YYYY/MM` layout, resume database, MD5 verification, retries with backoff, `--dry-run`, `--cookies` for headless servers, and support for 16 Amazon regions.
