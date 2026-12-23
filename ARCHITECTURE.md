# BreachLab architecture

## Deployment and trust

The first deployment is a single analyst on a trusted computer. A loopback-only Uvicorn process serves the Vite build and JSON API on one origin. React owns navigation and presentation. Python owns authorization, validation and storage. Local data stays in a private directory outside the source checkout. No cloud service, remote font, telemetry or API key is required at runtime.

The startup key is a random bearer capability for this process. The UI removes the launch fragment before rendering and keeps the key in tab session storage. API requests send it in an Authorization header. No ambient cookie, cross-origin API access or service worker is needed. Host and Origin checks complement authentication. Use the printed link only on the trusted computer. Browser extensions, shell scrollback, other processes under the same account and unencrypted disk access are outside this boundary. Restarting rotates the key. This is unsuitable for network sharing or multiple users.

## Components

- `frontend/src` holds typed API calls, routing, reusable components and module views. Hash routes keep a single entry document and preserve back/forward behavior.
- `backend/breachlab` holds the FastAPI factory, local access controls, SQLite connection lifecycle and domain modules. Each operation owns a short transaction. Foreign keys are enabled on every connection.
- `backend/tests` uses disposable databases. Browser checks exercise the production build against a real loopback server.

SQLite allows a zero-service start and atomic updates across modules. It serializes writers. Bound input sizes and avoid holding a write lock while parsing. For concurrent analysts, introduce an identity model, scoped authorization and a server database before serving traffic remotely.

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

Migration 002 creates the case, preferences, lab, evidence, analysis and evidence-link tables. The presence of a table does not imply a finished tool. Labs and events remain future work.

## Boundaries for later modules

Treat email, headers, URLs, logs and attachment metadata as untrusted data. Display plain text and inert indicators only. No embedded document renderer, automatic navigation or execution. Large or complex parsers need separate resource limits. External enrichment must start disabled and disclose exactly which data is sent. Training stays synthetic. Any future workloads require a separate execution boundary with no implicit host or network access. Backups and reports must respect evidence sensitivity.
