# Delivery plan

## 0.3.0

| Step | State | Scope |
| --- | --- | --- |
| 0 | Verified | Baseline, architecture, migration and packaging plan |
| 1 | Implemented | Protection, retention, backup and parser controls |
| 2 | Implemented | Passive intelligence, findings and provider consent |
| 3 | Implemented | Shared indicator inventory and provenance |
| 4 | Implemented | Artifact views, process trees and graph |
| 5 | Implemented | Case integration, playbooks and reports |
| 6 | Implemented | Synthetic network policy and scenario editor |
| 7 | Implemented | Native launcher and installation |
| 8 | Implemented | Guided onboarding and accessibility |
| 9 | Packaged · see native jobs | Verification, packaging and release |

## 0.2.0

Each step needs a working build, passing tests, updated docs and an explicit record of limitations before continuing. A navigation destination alone does not indicate feature support.

| Step | State | Outcome |
| --- | --- | --- |
| 0 | Complete | Local server, SQLite, navigation, design system, errors, tests and docs |
| 1 | Complete | Shared records, case index, dashboard, activity and preferences |
| 2 | Complete | Local EML ingestion, MIME parsing, header and authentication review, hashes and indicators |
| 3 | Complete | Added dedicated local inspection, signature and ZIP metadata checks and optional VirusTotal lookups. Provider requests tested with mocked responses only. |
| 4 | Complete | Implemented case evidence ingestion, source metadata, SHA-256 verification and append-only history. Local database owners can still modify storage. |
| 5 | Complete | Implemented EVTX, UTF-8 logs, CSV, JSON, JSONL, browser history and email events, UTC normalization, filtering, process views and correlation leads. |
| 6 | Complete | Added independent saved topologies, device settings, dragging, links, segments, firewall policies and revision checks. |
| 7 | Complete | Added repeatable synthetic containment, identity and segmentation scenarios, objectives, event logs, hints and revision history. |
| 8 | Complete | Connected synthetic runs and training email to preserved evidence, timelines, indicators and saved case narratives. JSON export and print-to-PDF are available. |
| 9 | Local features complete | Added named local analyst and report-review accounts, custom replayable policy goals, interactive event relationships, offline indicator matching and text reports. VM hosting and detonation remain deferred. |
| 10 | Complete | Prepared 0.2.0 with a local launcher, migration and recovery checks, bounded file validation, timeline indexes, clearer report limits and follow-up integrity checks. Verified a clean Linux installation. |
