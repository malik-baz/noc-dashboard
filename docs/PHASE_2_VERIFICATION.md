# Phase 2 verification — 2026-09-14

Phase 2 is complete. The existing Phase 1 foundation was extended with a working synthetic
network model and simulator. Phase 3 monitoring views and access control have not started.
No real network device, collector endpoint or OpenAI service was used.

## Delivered

- Four fictional sites, 64 Cisco-style devices and 232 interfaces with private management IPs.
- Nine domain tables, an Alembic migration, repeatable seed and persistent simulator checkpoint.
- Dedicated Compose simulator process with gradual telemetry, bounded history, automatic
  faults, threshold alarms, hysteresis, recovery events and incident correlation.
- Read-only inventory/detail/interface/history/alarms/events/incidents/sites/summary APIs.
- An API-backed simulator panel showing current counts, averages, alarms, events, observation
  timestamp and collection status. Five-second polling; SSE remains Phase 4 work.
- Synthetic-only contracts, transactional ingestion, input validation, documented limits,
  tests, and updated operating instructions.

## Results

| Verification | Observed result |
| --- | --- |
| `docker compose up --build -d --wait --wait-timeout 180` | Passed; production images built; five services healthy |
| Migration and seed on existing volume | Both exited 0; existing history/checkpoint preserved |
| Separate empty-volume stack | Passed; 64 up, 232 interfaces, zero alarms; all five services healthy |
| Backend suite | **74 passed**, two upstream deprecation notices |
| Backend Ruff lint | Passed |
| Backend Ruff formatting | Passed, 40 files formatted |
| Frontend suite on Windows | **19 passed** |
| Frontend suite in Linux Docker image | **19 passed** |
| ESLint | Passed, no lint warnings/errors |
| Next.js route generation and TypeScript | Passed |
| Next.js production build | Passed, including TypeScript and page generation |
| Prettier | Passed after correcting one test file |
| PostgreSQL migration/model agreement | `alembic check` passed in integration tests |
| Browser | Desktop and 390×844 mobile checked; no captured console errors/warnings |

The frontend install audit reported zero vulnerabilities at build time. Dependency notices
listed below are separate from ESLint findings and test failures.

## Runtime evidence

The first verified snapshot contained 64 up, zero down/degraded/unknown, 232 interfaces,
99.22% average health, 38.82% average CPU, 49.15% memory and 10.47 ms average latency.
These are observations from this run, not hard-coded UI values.

The running simulator completed a high-CPU incident on `CORE-SW-01`:

- Incident began at **03:01:15 UTC**; its high-CPU alarm appeared at **03:02:16 UTC**.
- Retained history included a **91.69% CPU** sample.
- Alarm and incident recovered at **03:03:22 UTC**, after the impairment ended.
- A subsequent packet-loss incident recovered on `EDGE-RTR-RUH-01`.
- The browser later displayed an interface-down incident on `DIST-SW-RUH-01`: 63 up,
  one degraded and one active alarm, without a page refresh.

Collection was deliberately paused with `docker compose stop simulator`. At saved
sequence **205**, the backend and same-origin frontend endpoint reported `stale`, the
browser explained that displayed device states were the last recorded states, and the
64 devices remained up. API readiness stayed healthy. After `docker compose start
simulator`, the UI automatically returned to `Collecting`; the sequence advanced past
205, reaching 227 during verification. The seed reran without resetting history.

Fresh initialization was tested under the separate Compose project `noc-phase2-smoke`,
using new volumes and localhost ports 3001/8001. Both migrations and seed ran successfully.
Its API reported 64 up, 232 interfaces and zero alarms. Only that temporary project's
containers, network and volumes were removed afterward. The main `noc-demo` remains running
on localhost:3000 and localhost:8000 with its history preserved.

## Test coverage

Unit tests exercise reproducible bounded baselines, private-address acceptance/rejection,
all seven fault types and recovery, CPU hysteresis, retained alarms during missing
telemetry, correlated packet loss/latency/errors, and fault ramps at 2/5/30-second cadence.

PostgreSQL domain tests use unique rollback-only schemas and verify:

- Complete repeatable seed; persisted metrics and checkpoint survive repeated seeding.
- Database enforcement of RFC1918 addresses.
- Due-time guard, restart-style checkpoint reads and separate history cadence.
- Alarm deduplication, single recovery events and new records on recurrence.
- AP unreachability, last-seen preservation, null resource metrics and restored reachability.
- Invalid observation batch rollback without partial device/history/checkpoint updates.
- Automatic incident/alarms linkage and recovery scheduling.
- Bounded metric retention without deleting audit events.
- Waiting/running/stale collector state separate from device reachability.
- Device filters, sorting, pagination, literal search, 404/422 responses and bounded history.
- Alarm/site/event summaries and unavailable write/reset routes.

Frontend tests verify fixed upstream endpoints, validated responses, failure sanitization,
live panel content, stale/waiting states, failed-refresh clearing, recovery, polling and
cleanup after unmount. Role-based permission and AI tool tests remain with their future
implementations; this phase only verifies that privileged HTTP mutations are unavailable.

## Commands run

From `C:\projects\noc-demo`, including iterative build/test runs:

```powershell
docker compose logs --tail=100 seed migrate
docker compose up --build -d --wait --wait-timeout 180
docker compose --profile test run --build --rm backend-tests
docker compose --profile test build backend-tests
docker compose --profile test run --rm --no-deps backend-tests ruff check .
docker compose --profile test run --rm --no-deps backend-tests ruff format --check .
docker compose --profile test run --build --rm frontend-tests
docker compose ps -a
docker compose logs --tail=20 seed simulator
docker compose stop simulator
docker compose start simulator

# Fresh-start verification only; separate disposable volumes and application ports
$env:FRONTEND_PORT='3001'
$env:BACKEND_PORT='8001'
docker compose -p noc-phase2-smoke up --no-build -d --wait --wait-timeout 180
docker compose -p noc-phase2-smoke down --volumes
```

The temporary port variables above were scoped to the verification command process, not
written to the project's `.env`. During development, the backend directory was bind-mounted
into the test container for Ruff formatting and quick pytest runs. Alembic autogeneration
produced revision `0002_synthetic_network`; its upgrade/downgrade was reviewed before use.
Integration tests execute `alembic upgrade head` and `alembic check` against PostgreSQL.
PowerShell `Invoke-RestMethod` checked readiness, summaries, alarm history and metric values.

From `frontend/`:

```powershell
npm test
npm run lint
npm run typecheck
node node_modules/prettier/bin/prettier.cjs --write src
node node_modules/prettier/bin/prettier.cjs --check src
```

The Docker frontend builder also ran `npm ci` and `npm run build`. Final formatting of the
new route test was checked separately after the full formatting scan identified it.

## Files changed

New backend domain/source files:

```text
backend/app/network/__init__.py
backend/app/network/models.py
backend/app/network/contracts.py
backend/app/network/alarm_rules.py
backend/app/network/ingestion.py
backend/app/network/schemas.py
backend/app/network/queries.py
backend/app/network/api.py
backend/app/simulation/__init__.py
backend/app/simulation/seed.py
backend/app/simulation/source.py
backend/app/simulation/engine.py
backend/app/simulation/runner.py
backend/app/simulation/healthcheck.py
backend/migrations/versions/0002_synthetic_network_synthetic_inventory_telemetry_and_.py
backend/tests/test_simulation_source.py
backend/tests/test_network_integration.py
```

Updated backend integration points:

```text
backend/app/core/config.py
backend/app/database/models.py
backend/app/main.py
backend/app/api/system.py
backend/app/services/health.py
backend/tests/test_health_api.py
```

New frontend files:

```text
frontend/src/lib/network.ts
frontend/src/app/api/network/route.ts
frontend/src/app/api/network/route.test.ts
frontend/src/components/simulation-status.tsx
frontend/src/components/simulation-status.test.tsx
```

Updated frontend/configuration/documentation:

```text
frontend/src/components/platform-dashboard.tsx
frontend/src/components/platform-dashboard.test.tsx
frontend/src/components/app-shell.tsx
frontend/src/app/layout.tsx
frontend/src/app/api/health/route.test.ts (formatting)
frontend/src/test/fixtures.ts
frontend/package.json
frontend/package-lock.json
docker-compose.yml
.env.example
README.md
simulator/README.md
docs/IMPLEMENTATION_PLAN.md
docs/PHASE_2_VERIFICATION.md
```

## Errors fixed and remaining work

Fixed the startup failure caused by SQLAlchemy interpreting a colon in an advisory-lock
string as a bind parameter; the lock suffix is now explicitly bound. Adjusted temperature
fault ramp and time-scaled smoothing so configured tick intervals still produce meaningful
faults. Corrected Python/TypeScript formatting findings. No failing checks remain.

Non-blocking dependency notices: Starlette recommends HTTPX2 for its test client and warns
about an AnyIO alias. npm reports the existing ESLint 9 version as unsupported and an
unreviewed `unrs-resolver` package lifecycle script; the installed toolchain built and tested
successfully. No dependency versions were upgraded during this phase.

Current intentional limits are documented in the README: no login/RBAC yet, read-only local
API, polling rather than SSE, individual-device faults rather than topology propagation,
raw bounded metric history without rollups, and indefinite alarm/event/incident audit
retention. Full monitoring views, operator controls and AI/RAG are later work.

**Recommended next phase: Phase 3**, the six monitoring pages plus secure demo accounts,
sessions and server-side role permissions, all wired to these real synthetic data APIs.
