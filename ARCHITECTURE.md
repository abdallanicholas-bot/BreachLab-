# BreachLab architecture

## Deployment and trust

The local deployment assumes a trusted workstation operator with optional named accounts. A loopback-only Uvicorn process serves the Vite build and JSON API on one origin. React owns navigation and presentation. Python owns authorization, validation and storage. Local data stays in a private directory outside the source checkout. No cloud service, remote font, telemetry or API key is required at runtime.

The startup key is a random bearer capability for this process. The UI removes the launch fragment before rendering and keeps the key in tab session storage. API requests send it in an Authorization header. No ambient cookie, cross-origin API access or service worker is needed. Host and Origin checks complement authentication. Use the printed link only on the trusted computer. Browser extensions, shell scrollback, other processes under the same account and unencrypted disk access are outside this boundary. Restarting rotates the key. This is unsuitable for network sharing. Named accounts use separate keys as described below.

## Components

- `frontend/src` holds typed API calls, routing, reusable components and module views. Hash routes keep a single entry document and preserve back/forward behavior.
- `backend/breachlab` holds the FastAPI factory, local access controls, SQLite connection lifecycle and domain modules. Each operation owns a short transaction. Foreign keys are enabled on every connection.
- `backend/tests` uses disposable databases. Browser checks exercise the production build against a real loopback server.

SQLite allows a zero-service start and atomic updates across modules. It serializes writers. Bound input sizes and avoid holding a write lock while parsing. Remote teams would require scoped authorization, managed identity and a server database.

## Shared data contract

Use opaque IDs, UTC creation timestamps, parameterized queries and explicit schema versions. These are the intended relationships, staged according to [the roadmap](ROADMAP.md).

| Record | Ownership and relationships |
| --- | --- |
| Investigation | Name, classification, description, state, notes and timestamps. Links to evidence by ID. |
| Lab | Owns a topology and simulated runs. A run may produce evidence with a lab ID. |
| Evidence | Original bytes, display name, source, byte count, SHA-256, import time. A case link must not rewrite the original. |
| Analysis | References source evidence and records parser version, observations and heuristic indicators. |
| Event | References evidence, source time with zone and normalized time. Relationships are hypotheses until reviewed. |
| Audit | Time, action and object identifier. Avoid raw content, tokens and case notes. |

## Workspace operations

The workspace endpoint returns summary rows and the last eight audit actions. Descriptions, notes and raw evidence stay out of this list. Tables filter and page in the browser. Move pagination to the backend before handling large collections. Refresh an open tab to see changes made elsewhere. Updates include the case revision in an atomic conditional write. A conflict returns HTTP 409 so the analyst can preserve unsaved notes. Display preferences are shared and last write wins.

Migration 002 creates the case, preferences, lab, evidence, analysis and evidence-link tables. Later migrations add custody, timelines, saved lab runs and report narratives.

## Email processing

1. The authenticated API accepts a raw RFC 822 body. The boundary counts received bytes, including chunked requests, before parsing. The submitted name is only a display label. No file is written using an input path.
2. The service hashes the input and passes bytes over stdin to a short-lived Python subprocess. The command, working directory and arguments are fixed. The server limits concurrency to two jobs per process and waits up to five seconds per job. On Linux the worker also sets 256 MiB address-space and three-second CPU limits. These limits bound cost, but the worker has the same OS identity and filesystem privileges as the server. It is not a sandbox.
3. Python's email parser decodes MIME. Text extraction, header interpretation and indicator rules produce plain data. HTML is parsed for text and web references without rendering. The client inserts strings as text. No URL or file is launched. Automatic parsing never performs network enrichment.
4. A short SQLite transaction stores the original bytes, re-hashes them after readback, and records the versioned result and audit action. Any failure rolls back the transaction. Only summaries go to the dashboard. The detail API and optional JSON export omit the raw source and attachment bytes.
5. Case links point at the same evidence ID. Linking during case creation is atomic. An existing case can link to multiple messages and an email can be associated with more than one case.

### Limits and evidence quality

The worker supports plain and HTML bodies, common encodings and ordinary MIME attachments. It rejects malformed structures it detects, nested messages and multipart attachments. A single message may contain up to 80 parts and 128 KiB of top-level headers. The first 128 KiB of decoded body content contribute to text and URL extraction. At most 100 unique HTTP(S) references of up to 2048 characters are listed. Uncommon encodings and alternative parts can lead to omissions or duplication. The raw record is independent of these display transformations.

The authentication parser reads common method/result tokens from Authentication-Results headers. It preserves conflicting values and does not establish header trust. Rules check repeated or ambiguous From fields, differing reply domains, reported failures, urgency, selected URL features and file extensions. A potentially active filename yields Elevated. Other matched rules or extraction limitations yield Review. Otherwise the label is No flags. No numerical risk score or definitive malware determination is produced. A matching SHA-256 at import checks that write only. Forensics provides later verification and a local handling history. Independent attestation and retention controls remain future work.

## Boundaries for later modules

Treat email, headers, URLs, logs and attachment metadata as untrusted data. Display plain text and inert indicators only. No embedded document renderer, automatic navigation or execution. Large or complex parsers need separate resource limits. External enrichment must start disabled and disclose exactly which data is sent. Training stays synthetic. Any future workloads require a separate execution boundary with no implicit host or network access. Backups and reports must respect evidence sensitivity.

## URL and attachment inspection

The email worker also inspects standalone file signatures and ZIP directories under the same bounds. The Phishing Analysis reputation action passes a domain or digest to the shared VirusTotal adapter. The Threat Intelligence view also supports explicitly approved IP and URL reports. See Threat Intelligence below for cache and rate limits. Other clients using the key share its provider quota. The service does not follow URLs. Redirect hints and internationalized names are heuristic only.

## Evidence and custody

Schema 004 captures inserts and links with SQLite triggers, including historical links labeled as prior. Analysis and custody actions append history. The database administrator can bypass these controls. Custody records are local working notes, without independent timestamps or digital signatures.

## Forensic timeline

Schema 005 stores a versioned derived index with source and record references. The worker reads EVTX with the Rust-backed evtx Python package, single-threaded and with checksum validation. An index is built once per evidence ID and shared by cases linking that evidence. Working limits are 20,000 rows per file, 60 rows per page and 20 suggestions within 15 minutes by actor, indicator or host and parent process. Coincidence, PID reuse and clock differences limit these heuristics. Interpret abbreviations and inferred dates against originals.

## Virtual network builder

Topologies contain at most 32 devices and 80 undirected edges. The model rejects duplicate addresses, dangling endpoints and parallel edges. Addresses represent simulation labels. There is no hypervisor, packet forwarding or system configuration.

## Defensive exercises

The model follows undirected links through switches, routers and firewalls between the first workstation and first server. A segment or subnet difference triggers crossing rules. Isolation removes a node from reachable paths. Scenarios grade simulated decisions and preserve the topology snapshot used for each run. There is no protocol emulation, scanning, credential testing or execution.

## Connected investigation reports

Schema 008 links each run to a case just once. Handoff preserves synthetic log bytes, a labeled training EML for containment and derived events within a single transaction. The report combines a fresh case snapshot with a revision-checked narrative. The printed version uses browser layout for Unicode and pagination. Raw files are excluded. Open the source case for the full index.

## Advanced local features

Named keys are randomly generated 256-bit bearer credentials. SQLite holds only their digests. Every request checks the current grant. A reviewer can only GET case reports and a reduced workspace index. Shared workstations need separate trusted OS and browser profiles. This model provides no tenant isolation, centralized identity or protection against the computer administrator. Custom exercises use validated model settings and record the goal with the run. Graph links show up to six possible matches with a text list for context. Current offline watchlist matches are separate from stored parser findings.

### Isolation evaluation

This build has no verified VM or attachment-detonation boundary. No guest control plane or malware execution is included. These would require an independently hardened runtime, isolated storage, explicit egress controls, resource ceilings, clean reset and platform tests. The current subprocess limits only bound supported parsing work.

## Release checks

The source launcher creates a project-local virtual environment. A digest of the package manifests, lockfile, frontend sources and build configuration controls repeat setup. A missing build or an explicit rebuild also triggers installation. The digest is a cache key. Only run a trusted source package.

Migration 010 adds time, category and custody lookup indexes. The UI requests handling history when an evidence row opens and cancels obsolete read requests. The server validates evidence in a worker with a restricted environment, checks the digest before parsing and rechecks stored bytes inside the write transaction before inserting events. Indexing a previously indexed item is skipped. Use explicit verification for later integrity checks. The report flags known mismatches and omissions when the timeline or indicator limits are reached.

Event timestamps retain the original representation alongside their UTC millisecond value where available. Browser export microseconds stay available for comparison. In the segmentation exercise, the visibility of service labels depends only on saved settings and the modeled path.

## 0.3.0 design review

Keep the React shell, FastAPI boundary, bearer roles, SQLite transactions and immutable evidence IDs. Avoid a second case store. After 010, migrations add lifecycle records, attributed lookup history, canonical indicators and observations, event attributes, case workflows and saved scenario versions. Cases resolve observations through evidence links, so a later link will also connect earlier results. A value match is a lead. It never automatically changes a case verdict.

Use a typed local analyzer and fixed, consented provider adapters. A remote lookup must name its destination and the exact value. Imported redirect records can be reviewed without an outbound URL client. There is no isolated web retrieval service. The simulator accepts declarative policies only. Real guests need a separate broker with independent resource limits, denied egress, disposable storage and reset validation.

The existing source launcher is easy to debug but depends on two toolchains. A PyInstaller folder bundle can ship a precompiled UI, native dependencies, interpreter and worker without runtime npm or extraction on every start. Build it separately for each OS. Keep the normal browser. Tauri would add a Rust toolchain, WebView differences and a second lifecycle for little gain here.

## Evidence protection and recovery

Migration 011 adds original length, lifecycle state and a passphrase-protected age identity. Original bytes use the age recipient format through pyrage, and encrypted backups and exports use the age passphrase format. The unlocked identity lives in process memory. Plain SQLite stays portable across native builds. SQLCipher would need separately tested platform builds and a database conversion strategy. Keep the host and its swap trusted. Snapshot creation and restoration use an in-memory SQLite image. Allow enough memory for the whole database.

The parser runs in an empty temporary directory with a reduced environment, Python audit restrictions on opens, sockets and process launches, and the existing limits. Native code can bypass Python restrictions. A dedicated OS identity or system sandbox needs platform-specific installation privileges. This build does not provide that boundary.

## Threat Intelligence

Schema 012 retains attributed report snapshots. The providers use fixed HTTPS destinations, no redirect following, 6-second socket timeouts and 1 MiB response limits. Local ceilings are four requests per minute, 500 daily for VirusTotal and 100 for AbuseIPDB. A missing key disables an adapter. Passive domain data can include registrar, dates, DNS, nameservers and recorded TLS details. IP reports may contain hosting, ASN, country and associated hostnames. No active DNS, reverse DNS, URL fetch or TLS probing occurs. The IP reverse name is computed locally. No findings establish intent.

## Indicator inventory

Schema 013 associates normalized indicators with original evidence, optional events, timestamps and actors. Existing evidence and analyses are indexed once. A URL preserves path and query case. Hosts use ASCII IDNA and IPs use canonical notation. File and process names retain case. Old derived results may have truncated fields. Cases are resolved from evidence links at read time. The inventory shows 40 results per page, up to 25 linked cases per row, 100 recent sighting links and 20 recent provider reports per detail.

## Artifact views and graph

Schema 014 adds structured event fields. Original times stay separate from inferred dates. Parsed actions use reported values, selected Windows event IDs or text heuristics. SQLite input is deserialized into worker memory with trusted schema disabled, query-only mode and predefined selects. Graph edges use the case membership join, event source ID and typed sightings. Graph search and process IDs can suggest associations. They cannot demonstrate execution or intent. Existing indexed records keep their prior derived fields.

## Investigation playbooks and case links

Schema 015 adds direct indicator links and a case membership view combining analyst links with evidence observations. Reports identify analyst context, recent provider summaries and exact shared values separately. Confidence refers to a possible relationship. Common values, simulations and reused filenames can be misleading. Case and report previews include the first 100 leads, each with up to ten associated cases. Saved playbook progress uses revision checks.

## Scenario versions

Migration 016 stores declarative goals and topology snapshots. Modeled DNS is a deterministic label mapping. Firewall policy and named service exclusions determine simulated paths. No ports are opened and no commands are accepted. Exercise history lists the latest 50 runs and the latest 50 saved versions per lab. VM lifecycle, resource enforcement, snapshot rollbacks and real isolated network execution remain outside the model.

## Standalone launcher

The launcher binds an available loopback port before opening the default browser. A short-lived, single-use fragment is exchanged for the server credential. Setup, backup, version checking and stop routes require the launch credential. The first-run analyst name is the audit identity for the trusted operator. The browser keeps the key in session storage. Named grants cannot use desktop controls. Uvicorn drains work on shutdown. Web setup avoids a WebView or privileged system installer. Closing a browser tab alone does not terminate the server. The browser and local OS remain trusted.

The bundled worker enters through a dedicated argument before server imports. It may read the exact bundled executable to load embedded modules on demand. That exception grants no access to other files in the installation root. Frozen assets and migrations are loaded from the bundle. New installations remember preferences in ~/.breachlab-launch.json, or launch.json in the configured BREACHLAB_HOME. There are no keys in this file. Separate packaged builds are required for each platform.

## Guided investigation

Migration 017 stores the guide choice by analyst display name. It is a convenience preference, never an access control. The guide follows the active route, reuses the real case, message, evidence and simulation screens and creates no automatic records. Finishing is self-directed. Dashboard counts include all inventory entries and indexed events, including training records.

## Release verification

A native job bundles the already-built UI and migrations, extracts its own archive to an empty folder and runs Chromium against that copy. The launcher test restricts PATH in the child process and removes Python environment overrides. It exercises one-time startup, saved workspace reentry, protected recovery with two different passphrases, a hash check and clean shutdown. The checksum file is a transfer check. Release signing remains separate.
