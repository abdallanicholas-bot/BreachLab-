# Changelog

## 2026-12-23 · Milestone 1

- Added dashboard counts from SQLite, recent activity, reusable tables, notifications, case creation, editing, search and status filters.
- Added UTC and local time preferences, table density and dashboard activity controls.
- Case writes detect stale edits and record audit events in the same transaction. Tabs refresh on reload or after a local save.
- Verified case and settings persistence, input rejection and conflicts. Forensic evidence imports and message parsing remain planned.

## 2026-12-23 · Milestone 0

- Added the local FastAPI server and React application, seven navigation destinations, private launch flow and manual tab lock.
- Introduced SQLite migrations, transaction helpers, an audit schema, API access checks and bounded request handling.
- Added Node, Python and Chromium checks and documented setup, tradeoffs and the delivery plan.
- Scope is single-user and local. Module-specific tools remain planned.
