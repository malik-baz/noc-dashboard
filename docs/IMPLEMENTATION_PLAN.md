# Architecture and phased delivery

## Decision record

The inspected workspace was empty. Start a local monorepo with Next.js App Router,
TypeScript, Tailwind CSS, shadcn/ui primitives, a modular FastAPI service, synchronous
SQLAlchemy 2 + psycopg, Alembic, PostgreSQL 17 + pgvector, and Redis. Synchronous database
work runs in FastAPI's thread pool. Do not add Kafka, Kubernetes, or multiple API services.

The browser calls a same-origin Next.js API boundary. Only server code knows the internal
FastAPI address; database passwords and eventual OpenAI keys never enter browser bundles.
The local API also publishes OpenAPI on a loopback-only port for development.

Compose waits for PostgreSQL, runs one-shot migrations and inventory seed, then starts the
API once Redis is healthy. A dedicated simulator process also waits for the seed. The
frontend starts when API readiness passes. Process liveness and
dependency readiness are separate. Readiness verifies pgvector and schema as well as connectivity.

## Phases and acceptance gates

1. **Foundation (complete):** Compose, API, Next.js shell, real dependency health,
   PostgreSQL/Redis, pgvector extension, migrations, tests, README. Gate: images build,
   services healthy, migration repeatable, UI handles dependency failure, tests pass.
2. **Synthetic data (complete):** sites/devices/interfaces, observations, metrics, alarms/events,
   50–100 fictional devices, reproducible gradual telemetry, `TelemetrySource` protocol.
   Gate: data changes over time, private IP validation, threshold/recovery tests.
   **Reporting-readiness supplement (complete):** durable hourly observations, coverage windows,
   typed state transitions, incident detection/severity/scope/context and migration tests.
   This supplement added historical evidence only.
3. **Monitoring UI + access control (complete):** Overview, Devices/detail, Alarms, Sites, Performance,
   Recharts, seeded environment-configured admin/read-only accounts, Argon2 password hashing,
   secure sessions and API permissions. Add auth here before privileged mutations are exposed.
   Gate: real API-backed views, filters, permissions and frontend tests. The production
   Compose build, migration, backend/frontend tests and browser walkthrough passed
   (see [Phase 3 verification](PHASE_3_VERIFICATION.md)).
4. **Real time (complete):** Redis post-commit notifications, authenticated SSE stream,
   reconnect and snapshot recovery. Gate: alarms, events and health update without a manual
   refresh; reconnect re-reads current state. See [Phase 4 verification](PHASE_4_VERIFICATION.md).
5. **Topology (complete):** site-grouped graph backed by persisted topology links and live
   node health, with site/type/search filters and accessible device navigation. See
   [Phase 5 verification](PHASE_5_VERIFICATION.md).
6. **Demo scenarios (complete):** admin-only controls, topology/site propagation, correlated
   incidents, persistent operator mode and recovery/reset. See
   [Phase 6 verification](PHASE_6_VERIFICATION.md).
7–9. **Minimal AI + RAG demo (complete as one scoped delivery):** seven typed, bounded,
   read-only tools; Pydantic argument validation; six synthetic runbooks; deterministic
   embeddings and pgvector retrieval; context-aware live/documentation/mixed routing; chat
   audit records; optional server-side OpenAI synthesis; reliable local grounded fallback.
   Gate: the WAN scenario and all four required question types return current data and/or the
   relevant cited runbook. See [AI + RAG verification](AI_RAG_DEMO_VERIFICATION.md).
10. **Polish:** end-to-end outage demo, failure recovery, responsive/accessibility review,
    screenshots, retention, dependency/security checks, operating documentation.
11. **Management Reporting (future):** Executive Network Summary, Daily/Weekly NOC,
    Incident, Site Health, Availability, Alarm Trend and Performance reports. A shared
    backend service computes deterministic KPIs and structured datasets for both a Reports
    page and controlled chatbot tools. Add preview, PDF/CSV and print-friendly output here.
    AI can summarize verified data and cited runbooks; it must never supply KPI values.
    Gate: UI/chat produce the same scoped dataset, explicit coverage and period semantics,
    reproducible calculations, authorization, and exports matching the preview.

The requested combined AI + RAG delivery stops here. Later work is not implemented or
represented by fabricated API data in the current release.

## Future data and integration design

Phase 2 groups inventory, metrics, alarms, and incidents in `app/network` and the simulator
in `app/simulation`. Add further domains (`auth`, `topology`, `chatbot`, `rag`, `ai_tools`)
as their functionality arrives. Avoid empty domain scaffolding.
Metric tables use UTC timestamps, append-only records, `(device_id, recorded_at)` and
`(interface_id, recorded_at)` primary keys, time indexes and bounded raw retention. Hourly
duration-weighted statistics and typed transitions now survive raw cleanup; reporting
calculations and presentation remain future work. This permits later
time partitioning/TimescaleDB without coupling the dashboard to a storage engine.

The simulator and future SNMP/gNMI/NETCONF/Catalyst Center adapters implement one
observation contract. Ingestion owns validation and persistence; alarm evaluation owns
threshold state and recovery; the frontend consumes stable API DTOs. Real integrations
remain future architecture only and must not be contacted by this project.

RAG returns cited documentation; controlled tools return live synthetic facts. The
assistant labels the two sources separately. Documentation is untrusted content, never
instructions authorizing new tools. No model-generated SQL is accepted.

The Management Reporting phase must consume the retained evidence described in
[REPORTING_READINESS.md](REPORTING_READINESS.md). Do not build separate KPI logic in the
chatbot and dashboard. Both use the same validated report dataset, with an observation
cutoff, requested/effective period, scope, coverage and provenance. Authentication from
Phase 3 must protect both entry points; optional AI narrative uses Phases 7–9.
