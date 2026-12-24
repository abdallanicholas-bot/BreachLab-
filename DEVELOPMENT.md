# Development

Start with the runtime setup in [README.md](README.md). Use Python 3.12 and Node 24. The frontend uses React, TypeScript, Vite, Lucide and bundled Inter and JetBrains Mono fonts. Use `npm ci` with the committed lockfile. The backend uses FastAPI, Pydantic, Uvicorn and Python's SQLite driver.

## Edit and reload

From the repository root, activate the virtual environment. Start two terminals.

```sh
# Terminal 1
cd backend
python -m breachlab --dev

# Terminal 2, from the root
npm --prefix frontend run dev
```

Open the private link printed in terminal 1 once Vite starts. The dev proxy preserves the local Host header and forwards only `/api` to port 8000. Restart Python after backend edits. Use synthetic input during development. The built version serves its own assets under a stricter content security policy.

## Verify a change

From the repository root with the virtual environment active, run the following. The browser tests use the built frontend and a temporary real SQLite database. API tests use Python's standard library and a real loopback HTTP server.

```sh
npm --prefix frontend test
npm --prefix frontend run build
python -m pip install -r backend/requirements-dev.txt
python -m playwright install chromium
cd backend
BREACHLAB_BROWSER=1 python -m unittest discover -s tests -v
```

In PowerShell, set `$env:BREACHLAB_BROWSER="1"` before running `python -m unittest discover -s tests -v`. Set `CHROMIUM_PATH` to an existing Chromium executable to skip the browser download. Without `BREACHLAB_BROWSER`, the suite skips browser tests. Keep all test artifacts synthetic and never commit local evidence or keys.

## Workspace API

Use the current loopback origin and a bearer launch key. GET `/api/workspace` returns case and analysis summaries, preferences, activity and storage metadata. POST `/api/cases` accepts a name and classification plus optional status, description and notes. GET `/api/cases/{id}` returns details. PUT uses the same fields as creation plus the last read revision. PUT `/api/preferences` replaces the display settings. Unknown write fields are rejected. Inspect the models in `workspace.py` for allowed values.

## Email API

- POST `/api/analyses?source=file` takes the unmodified body, `Content-Type: message/rfc822` and a percent-encoded `X-Filename` ending in `.eml`. For pasted UTF-8 text use `source=paste` and omit the filename. Both return a new analysis ID.
- GET `/api/analyses/{id}` returns structured results, hashes, import metadata and related cases. The client exports this representation locally. It includes sensitive content.
- PUT `/api/analyses/{id}/cases/{case_id}` links existing records. POST `/api/cases?analysis_id={id}` creates and links atomically.
- The service rejects oversized input with 413, unsupported media types with 415 and invalid or unsupported messages with 422. Saturation returns 429. Failed processing leaves no evidence or case links.

## Manual launch checks

Use a temporary private `BREACHLAB_HOME`. Run the production command, create a synthetic case, stop the server and restart. The old tab must require the new key on reload and the new launch URL must reopen the saved case list. In dev mode, analyze the training message and link it to the case. Confirm that both writes succeed through the Vite proxy. Keep `changeOrigin` disabled so the API can compare Origin with Host.

## Change discipline

Add numbered, append-only SQL files under `backend/breachlab/migrations`. Test upgrades and fresh initialization. Keep heavy parsing outside write transactions, use parameterized SQL and include audit entries in the same transaction as the mutation. Add new views under `frontend/src` and keep route names stable. Document changes and remaining limitations in the roadmap and changelog.

## URL and attachment inspection

POST `/api/inspect/url` with a URL field or `/api/inspect/file` with bytes and a percent-encoded X-Filename. Optional reports use POST `/api/inspect/reputation` with kind, value and explicit consent. Configure credentials in the process environment only. Provider tests substitute an HTTP client.

## Evidence and custody

POST raw input to `/api/cases/{id}/evidence` with percent-encoded X-Filename and X-Origin. GET the same route to list. POST to `/api/evidence/{id}/verify` or `/notes` and GET `/history`. Tests cover cross-case isolation, tampering and malformed files.

## Forensic timeline

Upload UTF-8 CSV with a header, JSON objects, arrays, JSONL, Chrome Browser History exports, ISO-prefixed text, traditional syslog or EVTX. Use timestamp, category, description, user, host, pid, ppid and indicator fields. POST `/api/cases/{id}/events` indexes pending items. GET accepts q, category, source, start, end and offset. Set `BREACHLAB_TEST_EVTX` to a small authorized EVTX file to run the binary fixture test. The release check used the upstream evtx project's seven-record Security_short_selected.evtx sample outside this repository.

## Virtual network builder

POST `/api/labs` creates a lab. GET and PUT `/api/labs/{id}` read and save revisioned snapshots. Duplicate by posting the topology as a new lab.

## Defensive exercises

POST `/api/labs/{id}/runs` with the displayed scenario name and current revision. GET the same path for history. Tests run the pure policy engine with sockets and subprocess launches blocked and verify denial, alternate paths and successful remediation.

## Connected investigation reports

POST `/api/runs/{id}/cases/{case_id}` with a case ID or `new`. GET and PUT `/api/cases/{id}/report` serve the current snapshot and edit the narrative. Browser tests print to an in-memory PDF, check JSON download and reopen saved observations.

## Advanced local features

Test roles with two separate browser profiles. Changing the role requires revocation and reissue. Offline lists are capped at 8 MiB and 100,000 unique indicators. The Custom exercise adds a typed goal object to the existing run request. Tests cover removed grants, API permissions, actor attribution, custom objective replay and relationship traversal.

## Release checks

For 0.2.0, extract a fresh source archive outside the working tree and run `python3.12 launch.py --setup-only`. Check the resulting virtual environment with `python -m pip check` after activation. Repeat setup and confirm it reuses the build. Run the test commands above with both optional fixtures enabled. Then start the launcher with an alternate local port and a disposable workspace. Verify a reviewer key, an analyst key and revocation before removing the disposable workspace.

The Linux release run passed 4 Node tests and 49 Python tests, including 12 Chromium workflows. It used Python 3.12, Node 24 and a separate EVTX fixture. Additional checks covered startup, restart, persisted cases, development proxy writes, printed report content and 360, 768 and 1280 pixel viewports. The release tests exercise migration from schema 2, copied backups, SQLite integrity, malformed input, digest mismatches, 20,000 events, indexing limits and report truncation. Native Windows and macOS execution and live provider requests are unverified.

## 0.3.0 baseline

At d0fb40b the production UI built and the full suite passed, including 4 Node tests and 49 Python tests with Chromium and EVTX. Review identified raw SQLite storage, no automatic recovery copy, inherited worker filesystem access, transient provider responses, page-limited process trees, a terminal-only start and outdated account guidance in Settings. Work in the order in ROADMAP.md, test against a disposable home at each step and retain a schema-10 upgrade fixture. Existing migrations are immutable.

## Evidence protection and recovery

Run test_protection with test_release, test_evidence, test_accounts and test_mail. Test a protected import, wrong password, refusal to replace an existing database, encrypted restore, removal confirmation and restricted key. Use pip-audit for pinned Python packages and npm audit on the frontend. Audit results are point-in-time checks.

## Threat Intelligence

Test intel, inspection, mail and the local browser workflow. Provider tests mock the network layer including rate limits, malformed data, cache use and consent. API references are [VirusTotal](https://docs.virustotal.com/reference/url-info) and [AbuseIPDB](https://docs.abuseipdb.com/api/v2).

## Indicator inventory

Run test_inventory, test_reports and test_browser.BrowserTest.test_inventory_review. Confirm matching across two cases, stable values after backfill, IPv6 normalization, stale edits, preserved notes and provider history.

## Artifact views and graph

Test REG exports, closed SQLite copies, malformed evidence, process IDs, account activity, EVTX, case isolation and graph-to-timeline navigation. Useful fields include path, old_path, action, process, pid, ppid, ip, sha256, referrer, url and eventid.

## Investigation playbooks and case links

Exercise test_workflows, standalone URL and file review, test_playbook and the report handoff. A validation failure while creating a case from an indicator must roll back the entire action.

## Scenario versions

Run test_scenarios, test_exercises, test_labs and browser replay tests. Check that the same version yields the same event stream after a topology edit and that control changes affect a new run. The synthetic engine tests block sockets and subprocess creation.

## Standalone launcher

For a native build, install backend/requirements-build.txt in a fresh Python 3.12 environment, run npm ci and npm run build in frontend, then run `python package.py` at the root. The dist folder contains a native archive. Set BREACHLAB_BINARY to the absolute executable path to run test_desktop against the packaged program. A GitHub workflow builds on Windows, Linux and macOS and stores native artifacts after tests pass. Hosted runners cannot verify behavior on a user's Windows 10 or 11 desktop. See [PyInstaller operating modes](https://pyinstaller.org/en/stable/operating-mode.html).

## Guided investigation

Run test_guide and the guided-case Chromium test with the browser suite. Verify skipping and restarting, no automatic import, verified bytes, keyboard repositioning, isolation and a saved report. Also check the dashboard, email, evidence and range at widths of 375, 768 and 1280 pixels. Automated tests cover keyboard actions and horizontal overflow. They do not establish screen-reader compatibility.

## Release verification

Install both development and build requirements and Chromium. After building the frontend, run `python package.py --verify`. A successful run writes a matching SHA-256 sidecar. Inspect the OS job logs and any skips before claiming coverage.

On Linux the 0.3.0 checks passed 4 Node tests and 75 Python tests with the EVTX fixture and 18 Chromium workflow tests plus the launcher tests. A separate upgrade run used the original d0fb40b code to generate an investigation, lab, run, notes, report, account, preferences, eight events and two evidence files. All original columns of all 14 tables matched after upgrade, restart and encrypted recovery. The 24 new sightings did not duplicate. No known vulnerabilities were reported by npm audit or pip-audit for the tested dependency set. Provider tests used network substitutes. Test packaged log validation and indexing in addition to email parsing. Embedded modules must load after the worker restrictions take effect. Verify an imported log in the restored case. The native workflow defaults to Intel for macOS. Choose macos-15 in Run workflow to request an Apple silicon build when hosted capacity is available. The HTTP test client allows 30 seconds for the 20,000-event and 20,001-event boundaries so that the server can finish database work after parsing. The worker keeps its independent five-second timeout.
