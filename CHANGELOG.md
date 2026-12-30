# Changelog

All notable changes to Komoot to Storage. The section of a version is used as the release notes on GitHub.

## v1.5.1 – 2026-12-30

### Fixed
- After a finished export the spinner kept turning; it is now replaced by a check mark.

## v1.5.0 – 2026-12-30

### Changed
- Exports run in the background: the browser starts the export and polls its status. Large exports with many tours no longer fail with a gateway timeout (504/524) behind reverse proxies, which showed up as a cryptic `Unexpected token '<'` error.
- Real progress in the web interface (number of converted tours, saving step) instead of simulated steps.

### Added
- API: `"async": true` starts the export in the background and returns `202` with a `job_id`; poll `GET /api/export/status/<job_id>`. Without `async` the API behaves as before.
- `MAX_RUNNING_JOBS` (default 4) and `JOB_TTL_SECONDS` (default 1800) settings.

### Fixed
- Error pages from a reverse proxy (HTML) are shown as a clear message instead of a JSON parse error.

## v1.4.4 – 2026-12-06

### Added
- `TRUSTED_PROXIES` setting: behind a reverse proxy (e.g. Nginx, Traefik) the real client IP is taken from `X-Forwarded-For`, so the rate limit applies per visitor instead of per proxy. Default `0` ignores the headers.
- `RATE_LIMIT=off` disables the export rate limit.

## v1.4.3 – 2026-11-16

### Fixed
- GPX track points had timestamps in 1970: Komoot now returns times relative to the tour start, which are converted to absolute times again.

## v1.4.2 – 2026-10-26

### Fixed
- ZIP download no longer saves an error response as a broken ZIP file.

## v1.4.1 – 2026-10-23

### Fixed
- Works with Python 3.15 (gevent 26.9.0).

## v1.4.0 – 2026-10-07

### Added
- Unique file names like the Komoot download: `YYYY-MM-DD_ID_Name.gpx`. The option `simple_filenames` keeps the old naming.

## v1.3.2 – 2026-05-04

### Changed
- Dependency updates.

## v1.3.1 – 2026-04-20

### Security
- Updated dependencies with known vulnerabilities.

## v1.3.0 – 2026-03-30

### Added
- Request IDs in logs and responses, graceful shutdown, request logging.
- Unit tests for routes and exporter.

### Security
- Security headers, stricter input validation, error handlers and `robots.txt`.
- API download guard and timeouts for all external requests.

### Fixed
- UTC timestamps and S3 content type.

## v1.0.1 – 2026-03-14

### Security
- Updated Flask (vulnerability fix).

## v1.0.0 – 2026-03-14

### Added
- Download as ZIP: export GPX files directly in the browser.
- WebDAV storage backend.

### Fixed
- S3 settings are only shown when S3 is selected.

## v0.2.0 – 2026-02-14

### Added
- Progress indicator during the export.
- Rate limiting and API documentation.
- Localized error messages.

### Fixed
- Complete German/English translation.

## v0.1.0 – 2026-02-14

### Added
- German and English user interface.
- Local storage via volume mount and `SELF_HOSTED` mode for optional features.
- Docker health check.
