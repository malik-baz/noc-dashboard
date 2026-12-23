# NOC Console — Synthetic Network Lab

A portfolio internship project for a Network Operations Center dashboard. It monitors
fictional Cisco-style infrastructure using a continuously running synthetic simulator.
No Cisco devices, company networks, SNMP endpoints, real customer information, device
credentials, or production services are needed or contacted.

**Current release: synthetic NOC monitoring and incident demo.** The dashboard includes
network status, alarms, topology, incident scenarios, and a management report.

The bundled assistant uses keyword-based routing, seven fixed read-only network tools,
and retrieval from six synthetic runbooks. By default, it formats answers from those results
without a language model. An optional OpenAI integration is implemented, but model-backed
responses have not been verified in this setup. The default assistant should not be presented
as a working generative-AI feature. See [assistant implementation notes](docs/AI_RAG_DEMO_VERIFICATION.md)
for the original development checks.

The presentation build also includes one deliberately small **Management Report — Last 24
Hours** page. Its KPIs, executive summary, incident table, attention sites and recommendations
are calculated deterministically from retained synthetic history; it works without OpenAI and
supports browser Print / Save as PDF. No broader reporting suite or export service is included.

**Reporting-readiness update:** migration `0003_reporting_history` adds durable hourly
metrics, collection coverage, typed state transitions and incident context. Management
Reporting is planned as Phase 11, accessible through both a Reports page and controlled
chatbot tools. Neither entry point nor exports are implemented yet.
See [the reporting-readiness design and audit](docs/REPORTING_READINESS.md).

## Run locally

Prerequisites: Docker Engine/Desktop with **Linux containers** and Docker Compose v2.
Allow approximately 4 GB of available memory and several GB of disk for the first build.
Internet is needed for initial images/packages. No OpenAI key is required for the dashboard
or the default rule-based assistant. Optional model-generated responses require separate
OpenAI configuration and verification.

From this directory:

```sh
docker compose up --build
```

- [Console](http://localhost:3000)
- [System status](http://localhost:3000/system)
- [FastAPI documentation](http://localhost:8000/docs)
- [Network summary](http://localhost:8000/api/v1/network/summary)
- [API readiness](http://localhost:8000/health/ready)

No `.env` setup is required: Compose supplies clearly labeled local development database,
Redis and demo account passwords. To customize them, copy `.env.example` to `.env` before first launch
(`cp .env.example .env`, or `Copy-Item .env.example .env` in PowerShell). Never commit `.env`
or reuse demo passwords elsewhere.

The `migrate` and `seed` containers should exit successfully with code **0**. Five services remain
running: PostgreSQL, Redis, FastAPI, Next.js, and the simulator. The simulator writes its
first observation immediately; the console receives live change hints after each tick
and polls while disconnected. Service health refreshes every 15 seconds. A fresh
environment begins with 64 healthy devices and no alarms.

## What works now

- Dark responsive Next.js shell with shadcn/ui primitives, dependency status, loading,
  unavailable, retry, and stale telemetry states.
- Four sites: Riyadh HQ, Jeddah Branch, Dammam Branch, Main Data Center.
- 64 devices: 8 routers, 20 switches, 4 firewalls, 32 wireless access points; 232 interfaces.
- Fictional `CORE-SW-01`, `CORE-SW-02`, `DIST-SW-RUH-01`, `EDGE-RTR-JED-01`,
  `FW-RUH-01`, `AP-RUH-01`, and related names, models, versions and serial identifiers.
- RFC1918 IPv4 management addresses validated both by Pydantic and PostgreSQL constraints.
- Gradual CPU, memory, temperature, latency, loss and bandwidth, interface utilization and
  monotonic error counters; device status, health, uptime, last observation and last seen.
- Append-only metric samples, threshold alarms with hysteresis, recovery events, and
  automatic temporary faults with incident records.
- Searchable/filterable/paginated inventory and alarm APIs with validated inputs and sessions.
- NOC Overview, Devices/detail, Alarms, Sites and Performance pages backed by fixed APIs.
- Admin-only alarm acknowledgment and operator closure, with separate audit events.
- Authenticated SSE for alarm, event, device-health and metric refresh; reconnecting
  browsers re-read current snapshots, with polling fallback and a visible stream state.
- Site-grouped topology with routers, switches, firewalls, access points, six fictional WAN
  paths, persisted relationship types, live health colors, filters and device-detail links.
- Persistent simulator checkpoint, repeatable seeding, bounded history pruning, and actual
  database, pgvector, Redis, schema and simulator health checks.
- Hourly duration-weighted history retained independently of raw samples, with collection
  gaps kept unknown, and incident scope/severity/detection evidence for future reports.
- Rule-based NOC assistant with seven fixed read-only tools, keyword-based routing,
  pgvector runbook retrieval, source citations, and persisted chat audit records.
  Optional OpenAI responses are implemented but have not been verified in this setup.
- One print-friendly 24-hour management report backed by duration-weighted history and current
  device/alarm state, with unsupported KPIs shown as unavailable.

## Architecture

```mermaid
flowchart LR
    Browser[Browser: NOC Console] -->|same-origin /api routes| Next[Next.js / TypeScript]
    Next -->|fixed internal HTTP endpoints and session cookie| API[FastAPI: role-checked APIs]
    API --> DB[(PostgreSQL 17 + pgvector)]
    API -->|login throttle, subscribe| Redis[(Redis)]
    Migrate[Alembic: one-shot migrations] --> DB
    Seed[Idempotent inventory seed] --> DB
    Source[SyntheticSimulator: pure observation source] --> Ingest[Validated ingestion and alarm evaluation]
    Ingest -->|atomic tick and checkpoint| DB
    Ingest -->|post-commit hint| Redis
    DB -->|previous observations| Source
    API -->|stored links + live node state| Topology[Topology visualization]
    Redis -->|change hint| API
    API -->|authenticated SSE via Next| Browser
    API --> Assistant[Rule-based assistant: tools + runbook retrieval]
    Assistant -. optional, unverified integration .-> OpenAI[OpenAI API]
    Assistant -->|vector similarity over synthetic chunks| DB
```

Next.js App Router, TypeScript, Tailwind CSS and owned shadcn/ui primitives form the UI.
FastAPI/Pydantic provide typed APIs. SQLAlchemy 2 + psycopg and Alembic manage PostgreSQL;
pgvector stores and retrieves the synthetic runbook chunks. Redis carries short-lived change hints; the
database is still the source of truth. Recharts renders observed telemetry with
missing-data gaps. One SSE connection per signed-in browser tab triggers API refetches
for visible views. Every connection requests a fresh snapshot, so missed Pub/Sub messages
are harmless. Disconnected views poll at their original cadence, and connected views have
a 60-second safety refresh.

The simulator is a dedicated Compose process sharing the backend image and domain code,
with no extra HTTP service or worker. Its `TelemetrySource` protocol returns typed
observations; ingestion owns validation, snapshots, history, alarms, and events. The
current source performs no I/O. All generated values are synthetic, even when they model
Cisco-style equipment.

Compose starts PostgreSQL, migrations, and seed in order. The backend also waits for Redis;
the frontend waits for API readiness. The simulator waits for seed completion. API
readiness remains separate from telemetry freshness so saved observations remain readable
when collection stops. Only application ports are published, bound to `127.0.0.1`.

## Project structure

```text
noc-demo/
├── frontend/
│   ├── src/app/                  # Monitoring pages, login, system status, fixed API proxy
│   ├── src/components/           # Shell, monitoring views, charts, shadcn/ui primitives
│   ├── src/lib/                  # Validated response contracts
│   ├── package-lock.json
│   └── Dockerfile                # dependencies / test / builder / runtime
├── backend/
│   ├── app/api/                  # Health and platform capabilities
│   ├── app/auth/                 # Seeded users, Argon2id, sessions and permissions
│   ├── app/core/                 # Validated synthetic-only settings
│   ├── app/database/             # Engine, session, model registration
│   ├── app/ai_tools/             # Fixed read-only tool registry and argument schemas
│   ├── app/chatbot/              # Routing, synthesis, API and chat audit models
│   ├── app/network/              # Models, observation contracts, ingestion, alarm rules, APIs
│   ├── app/rag/                  # Synthetic runbooks, embeddings, seeding and retrieval
│   ├── app/simulation/           # Seed, pure source, engine, runner, health check
│   ├── migrations/               # Foundation, synthetic history and authentication
│   ├── tests/                    # Unit and PostgreSQL integration tests
│   └── Dockerfile
├── simulator/README.md           # Simulator operations and source contract
├── docs/IMPLEMENTATION_PLAN.md
├── docs/PHASE_1_VERIFICATION.md
├── docs/PHASE_2_VERIFICATION.md
├── docs/PHASE_3_VERIFICATION.md
├── docs/PHASE_4_VERIFICATION.md
├── docs/PHASE_5_VERIFICATION.md
├── docker-compose.yml
├── .env.example
└── README.md
```

## Synthetic monitoring and incidents

The seed runs transactionally under a database advisory lock. Subsequent launches retain
inventory, metrics, alarm history and simulator state; changing the seed environment
variable does not silently reset an existing environment. No historical telemetry is
invented during seeding. Timestamps are UTC; history starts at the first actual tick.

Each tick combines the preceding observation, a smooth periodic baseline, and seeded
bounded noise. Faults move affected metrics toward an impaired target and recover gradually.
Unreachable devices have null resource readings, 100% probe loss and zero interface traffic;
`last_seen` preserves the last successful observation. Administratively shut interfaces
are excluded from interface-down alarms. Aggregate bandwidth is the sum of observed
interface traffic, **not unique end-to-end or WAN throughput**.

Thresholds use separate raise and clear values:

| Condition | Raise | Clear | Severity |
| --- | --- | --- | --- |
| CPU | ≥80% | ≤72% | Major |
| Memory | ≥85% | ≤78% | Major |
| Temperature | ≥75°C | ≤68°C | Warning |
| Latency | ≥100 ms | ≤70 ms | Warning |
| Packet loss | ≥3% | ≤1% | Major |
| Admin-up interface becomes down | Operationally down | Operationally up | Major |
| Device / AP unreachable | Unreachable | Reachable | Critical |

Repeated threshold breaches update one active alarm; recovery resolves it and adds one
event. A later recurrence creates a new alarm. Existing resource alarms are retained during
unreachability because missing telemetry does not demonstrate recovery.

By default the first fault starts after five minutes: high CPU on `CORE-SW-01`. Subsequent
faults rotate through packet loss, interface-down, AP offline, high memory, high temperature,
and latency. One fault runs at a time for 90 seconds; its incident stays active until the
related alarms recover. The next quiet interval begins after recovery. These scheduled faults
affect one device. Any action in Demo controls pauses this schedule and enters persistent
operator mode, where the correlated scenarios described below are available.

| Environment variable | Default | Allowed values / meaning |
| --- | --- | --- |
| `SIMULATOR_SEED` | `2026` | Initial seed, 0–2147483647; persisted on first seed |
| `SIMULATOR_TICK_SECONDS` | `5` | 2–30 seconds between ticks, plus processing time |
| `METRIC_HISTORY_SECONDS` | `15` | 5–300; saved on the first tick at/after this interval |
| `METRIC_RETENTION_HOURS` | `24` | 1–168; bounded cleanup every five minutes |
| `SIMULATOR_INCIDENTS` | `true` | Set false to prevent new automatic faults |
| `INCIDENT_INTERVAL_SECONDS` | `300` | 120–86400, quiet interval before the next fault |
| `INCIDENT_DURATION_SECONDS` | `90` | 90–180, impairment duration; recovery takes additional time |

Update `.env` and run `docker compose up -d` to apply configuration. An already active
incident finishes and recovers even when automatic incidents are disabled. Restarting the
simulator retains sequence, prior observations, errors, open incident and history. Missed
ticks are not backfilled; uptime advances by simulated collection time. This avoids
pretending that measurements were collected while stopped.

### Database and retention

`sites`, `devices`, `interfaces`, `device_metrics`, `interface_metrics`, `alarms`, `events`,
`incidents`, and `simulator_state` extend the foundation's `platform_state` table.
`users` and `user_sessions` hold Argon2id hashes and revocable hashed session tokens.
`topology_links` holds validated fictional device relationships independently of interface
telemetry, so future collectors can replace connectivity evidence without changing the UI.
Alarm resolution now records `operator` or `recovery`; pre-upgrade resolutions remain
unknown rather than being assigned an invented cause.
The reporting-readiness update adds `collection_windows`, `device_hourly`, `interface_hourly`,
and `incident_affected_devices`. Events and alarms snapshot their scope; incidents retain
detection, peak severity, cause/impact, resolution and follow-up context.
Device/interface snapshots serve current reads; metric primary keys contain entity ID
and timezone-aware timestamp, with separate time indexes for cleanup. These keys permit
later partitioning/TimescaleDB migration without changing API contracts.

At default cadence, approximately 1.7 million metric rows are written per day across the
two history tables. Cleanup removes up to 10,000 expired rows per table per five-minute
pass; deletion can take multiple passes after a long pause. Event/alarm/incident audit
history and hourly aggregates are retained indefinitely in this phase. Hourly rows add
at most 7,104 rows/day for this fixed inventory, roughly 2.6 million/year, independently
of raw history. Long-running installations will need partitioning and an archive policy.
A 7-day raw-metrics API range returns only retained raw samples; it does not silently
substitute aggregates. Hourly statistics are stored for the future reporting service.

A row lock and persisted due time serialize simulator ticks. Observations, history, alarm
transitions, incident updates and checkpoint commit together. Invalid batches roll back;
a successful commit advances the simulator health heartbeat. A stale simulator never
silently turns all devices down.

## Monitoring API

Explore schemas and query validation in [FastAPI docs](http://localhost:8000/docs).

| Endpoint | Purpose |
| --- | --- |
| `GET /health/live`, `/health/ready` | Process liveness and five real dependency checks |
| `GET /api/v1/system` | Version, phase, implemented capabilities |
| `POST /api/v1/auth/login`, `/logout`; `GET /me` | Local demo sessions, role and sign-out |
| `GET /api/v1/network/summary` | Status counts, averages, site health, recent events/incidents |
| `GET /api/v1/simulator/status` | Checkpoint and waiting/running/stale collection status |
| `GET /api/v1/devices` | Literal search; site, status, type, active severity filters; sorting |
| `GET /api/v1/devices/{id}` | Device metadata and latest observed values |
| `GET /api/v1/devices/{id}/interfaces` | Interface snapshots and connected device hints |
| `GET /api/v1/devices/{id}/metrics` | Latest retained samples within 15m/1h/6h/24h/7d |
| `GET /api/v1/interfaces/{id}/metrics` | Paginated interface history, newest first |
| `GET /api/v1/alarms` | Severity, active/resolved/all, device and site filters |
| `POST /api/v1/alarms/{id}/acknowledge`, `/resolve` | Admin-only audited operator actions |
| `GET /api/v1/performance` | Bounded 15m/1h/6h raw and 24h/7d hourly chart buckets |
| `GET /api/v1/live` | Authenticated SSE snapshot, change and heartbeat hints |
| `GET /api/v1/topology` | Stored links joined to current device/site health; optional site scope |
| `GET /api/v1/events` | Recent events, time-window and device filters |
| `GET /api/v1/incidents`, `/api/v1/sites` | Incident history and per-site health |
| `POST /api/v1/assistant/query` | Context-aware controlled tools + cited pgvector runbooks |
| `GET /api/v1/reports/management-24h` | Deterministic 24-hour management report dataset |

Except health and platform capabilities, `/api/v1` domain reads require a valid session.
Operator changes require the admin role and an origin-checked custom request header.
The browser uses an allowlisted same-origin Next.js proxy that forwards only the session
cookie and request. Login is throttled through Redis; logout revokes the token. The
database stores token hashes. `SameSite=Strict`, `HttpOnly` cookies are used;
`COOKIE_SECURE=false` supports loopback HTTP and must be true behind HTTPS.

List pages use `limit` (max 200) and `offset`. Device metrics allow up to 1,000 samples,
return them oldest first for charting, and set `truncated` when older matching samples
were omitted. Unknown resources return 404 and invalid query values return 422. Sorts
use a fixed allowlist and SQLAlchemy binds all search/filter values. Chart buckets use
sample means for 15m–6h, hourly duration-weighted values for 24h–7d, and preserve gaps.
Hourly error rates are unavailable because retained hourly data omit counter differences.
No endpoint accepts
SQL, commands, source URLs, credentials, or arbitrary code.

## Docker commands and verification

```sh
docker compose up --build -d --wait --wait-timeout 180
docker compose ps -a
docker compose logs --tail=100 backend migrate seed simulator frontend

docker compose run --rm migrate
docker compose run --rm seed
docker compose exec backend alembic current
docker compose exec backend alembic check

# Observe stale collection status, then resume the existing checkpoint
docker compose stop simulator
docker compose start simulator

# Retains database/cache volumes
docker compose down
```

`docker compose down --volumes` deletes this demo's database/cache data. Use it only for
an intentional clean environment; it is not the future Reset Environment control.
Changing `POSTGRES_PASSWORD` after initialization does not update the stored database
role password. Keep the original, explicitly update the role, or deliberately recreate the
disposable volume. Use `FRONTEND_PORT` / `BACKEND_PORT` to resolve application port conflicts.

With the stack running:

```sh
docker compose --profile test run --build --rm backend-tests
docker compose --profile test run --rm backend-tests ruff check .
docker compose --profile test run --rm backend-tests ruff format --check .
docker compose --profile test run --build --rm frontend-tests
docker compose --profile test run --rm frontend-tests npm run lint
docker compose --profile test run --rm frontend-tests npm run typecheck
```

Backend coverage includes deterministic smooth metrics, all fault types, hysteresis,
private-address validation, transactional ingestion, deduplication/recovery, incident
lifecycle, history retention, restart checkpoint, device/alarm APIs, validation and blocked
write routes. Phases 3–4 add session, role, alarm audit, performance and live-stream tests.
Domain integration tests use isolated rollback-only PostgreSQL schemas,
leaving demo telemetry intact. Frontend tests exercise the API boundaries, status panel,
automatic polling, stale/unavailable handling, retry and SSE invalidation. Targeted AI tests
cover routing, every tool validation boundary, pgvector relevance, citations, context and the
exact WAN-outage workflow.

See [Phase 1 verification](docs/PHASE_1_VERIFICATION.md) and
[Phase 2 verification](docs/PHASE_2_VERIFICATION.md),
[Phase 3 verification](docs/PHASE_3_VERIFICATION.md), and
[Phase 4 verification](docs/PHASE_4_VERIFICATION.md), and
[Phase 5 verification](docs/PHASE_5_VERIFICATION.md), and
[Phase 6 verification](docs/PHASE_6_VERIFICATION.md) for observed commands and results.

For local frontend development, stop the frontend container to free port 3000, then run
`npm ci`, `npm run dev`, `npm test`, `npm run lint`, `npm run typecheck`, and `npm run build`
inside `frontend/`. The server defaults to `http://127.0.0.1:8000`; override server-only
`BACKEND_INTERNAL_URL` when using a different backend port. Docker uses Node 24; the
local toolchain was tested with Node 22.17. Fonts are local/system fonts.

Python 3.12 users can install `backend/requirements-dev.txt` in a virtual environment and
run `pytest -q -m "not integration"`. The Docker workflow supplies PostgreSQL and Redis
configuration for integration tests and application startup.

## Demo accounts and next phases

The one-shot seed creates two local development accounts. Change their passwords in
`.env` before sharing a local demo; changing them on a later seed revokes existing sessions.

| Role | Username | Default local password | Allowed actions |
| --- | --- | --- | --- |
| Admin / Demo Operator | `demo-admin` | `Admin-Demo-2026!` | View data; manage alarms; trigger and recover demo incidents |
| Read-only NOC User | `demo-viewer` | `Viewer-Demo-2026!` | View dashboards, devices and alarms |

These are development defaults, never infrastructure credentials. An operator-closed alarm
does not change device status or imply physical recovery. Persistent fault conditions will
raise an alarm again at the next tick. Use the **Demo controls** sidebar entry to change
the synthetic fault itself. Read-only users cannot trigger or reset incidents.

### WAN outage demonstration

1. Open [the console](http://localhost:3000), sign in as `demo-admin`, and open **Demo controls**.
2. Click **Normal Operations** to recover any scheduled incident and pause automatic faults.
3. Click **Trigger WAN Outage**. `EDGE-RTR-RUH-01` becomes down; 15 other Riyadh devices
   degrade on a congested backup path. Other sites remain healthy.
4. Open **Topology** and **Alarms**. The router is red, Riyadh dependencies are amber,
   and reachability, packet-loss and latency alarms share one incident. The overview,
   device history and event feed update through SSE.
5. Open the assistant page and ask **What happened?**. In the default rule-based mode, the
   response is formatted from live tool results and citations from **Synthetic WAN Outage Troubleshooting**.
6. Ask **How should I troubleshoot this?** to retrieve the runbook investigation steps.
7. Return to **Demo controls** and click **Normal Operations** or **Reset Environment**.
   All devices return to up, related alarms resolve through recovery, and the incident closes.
8. Check the overview and resolved alarms. Historical observations and recovery events remain.

### Scenario behavior

| Scenario | Synthetic impact |
| --- | --- |
| WAN Outage | Primary Riyadh edge router down; 15 site devices degraded over backup WAN |
| Core Switch Failure | CORE-SW-01 down; 12 switching/wireless dependencies degraded, following stored topology |
| High CPU | CORE-SW-01 at high CPU with increased probe latency |
| Packet Loss | Jeddah edge path loss and interface errors; all 16 Jeddah devices degraded |
| Multiple AP Failures | Four Riyadh APs unavailable; wired devices remain up |
| Site Outage | All 16 Dammam devices unavailable |

One active incident is allowed at a time (a second trigger returns HTTP 409). Each action
atomically records observations and metric history, evaluates alarms and state transitions,
and publishes a live-update notification only after commit. Operator faults have an abrupt
onset for demonstration; subsequent observations vary gradually. A 15-minute safety timeout
removes the impairment and the regular recovery logic clears remaining alarms.

Normal Operations and Reset Environment have the same non-destructive recovery behavior:
healthy baseline readings, cleared active faults, retained metrics/incidents/events and
monotonic interface error counters. Both pause scheduled incidents. Manual mode and incident
scope persist across restarts; a restart does not re-enable automatic faults. Version 1 has
no UI toggle back to automatic mode. Migration `0006_demo_mode` adds the persistent flag.

Authenticated `GET /api/v1/demo/status` exposes the catalog and active incident scope.
Admin-only `POST /api/v1/demo/actions` accepts a validated `scenario` name; it uses the
existing session, role and CSRF protections. The browser proxy only permits these fixed paths.

## Rule-based assistant and optional OpenAI integration

The default assistant does not use a language model. `POST /api/v1/assistant/query` uses
keyword rules to classify each question as live, documentation or mixed.
Live routes execute only fixed SQLAlchemy queries behind Pydantic schemas:
`get_down_devices`, `get_degraded_devices`, `get_device_details`, `get_active_alarms`,
`get_site_health`, `get_recent_events`, and `get_incident_summary`. Unknown tools and extra,
invalid or out-of-range arguments are rejected. There is no SQL, code, URL or command input.

The seed splits six clearly synthetic runbooks into 18 titled sections. A deterministic
256-dimensional feature-hash embedding keeps seeding repeatable and offline; PostgreSQL
pgvector performs cosine similarity search and returns the top three cited chunks. This
small-corpus embedding is intentionally scoped to the bundled demo knowledge base.

For mixed questions the router first gathers current facts, adds the active incident kind to
the retrieval query, and retrieves the matching runbook. If `OPENAI_API_KEY` is configured,
the backend sends only the synthetic question, validated tool results and retrieved chunks to
the OpenAI Responses API. `store=false` is set and the key never reaches the browser.
This optional model-backed path has not been verified in this setup. A configured key alone
does not establish that a model call succeeds. If the key is absent or the request fails, a
deterministic local formatter answers from the same evidence. The UI labels the mode, route,
tools and source sections; chat messages retain grounding metadata for local audit.

Runbooks cover WAN outage, high CPU, packet loss, interface/device unreachable, core switch
failure and NOC incident escalation. They contain no real organization or customer data.

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | empty | Optional server-only OpenAI credential |
| `OPENAI_MODEL` | `gpt-5.4-mini` | Responses API model used when a key is configured |
| `ASSISTANT_MAX_OUTPUT_TOKENS` | `700` | Validated response cap, 200–2000 |

## Future integrations and known limitations

`TelemetrySource` separates observation collection from ingestion and dashboard APIs.
Future SNMP, syslog/trap, gNMI, NETCONF/RESTCONF or Catalyst Center adapters could normalize
into these contracts. Only `SyntheticSimulator` exists and is allowed by configuration;
real adapters require separate authorization and an explicit source-policy change.

This remains a local internship demo, not a production deployment:

- Keep application ports on localhost. This demo has basic two-role access control and
  login throttling, but no TLS termination, backup policy, restricted runtime database role,
  password recovery, or enterprise identity provider.
- SQLAlchemy predicates and Pydantic schemas
  validate inputs; unexpected API errors and simulator retry logs are sanitized.
- Redis Pub/Sub notifications are transient; they carry no metric data and are not a durable
  event log. A connecting/reconnecting browser re-reads the latest authorized API snapshot.
  Open streams revalidate sessions every 15 seconds; logout closes the browser stream.
- Scenario targets are fixed fictional devices/sites. Propagation models congestion and
  loss of redundancy; it is not a routing protocol or physical port-level simulation.
- The RAG corpus is fixed and small, embeddings are local feature hashes, there is no document
  management UI or advanced retrieval evaluation, and chat sessions are single-turn in the UI.
- OpenAI-backed synthesis is optional and unverified in this setup. It requires network access,
  a valid key, an accessible model, and a successful API response. The checked-in tests exercise
  the deterministic grounded mode and do not make paid external API calls.
- Raw histories remain bounded; durable hourly statistics support future longer reports.
  Collection gaps, pre-upgrade history and partial-hour limitations must be disclosed.
- Two upstream Starlette test-client deprecation notices remain; they do not fail tests.

## Screenshots

Reserved for verified screenshots as monitoring views are delivered:

- [ ] Full NOC Overview and synthetic telemetry
- [ ] Device detail and historical charts
- [ ] Alarm console and incident scenario
- [ ] Topology during a WAN outage
- [ ] Rule-based assistant response with live evidence and runbook citations

See [the implementation plan](docs/IMPLEMENTATION_PLAN.md) for development history and planned work.
The dashboard and default rule-based assistant can run without an OpenAI key; optional
model-generated responses remain unverified in this setup.
