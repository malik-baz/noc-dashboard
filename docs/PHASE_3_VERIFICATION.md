# Phase 3 delivery and verification

## Scope

The Phase 3 source adds a login screen, seeded Admin / Demo Operator and Read-only NOC
accounts, Argon2id password hashes, revocable eight-hour HTTP-only session cookies,
Redis-backed login throttling, role checks on monitoring endpoints, and audited alarm
acknowledgment/operator closure. A fixed same-origin Next.js proxy forwards only an
allowlisted path and the valid session cookie. Backend query parameters and state changes
remain validated by FastAPI. The simulator, existing history and prior migrations are
preserved; migration `0004_authentication` adds `users`, `user_sessions`, and a nullable
alarm `resolution_source` that separates operator closure from observed recovery.

The NOC Overview, Devices, Device Detail, Alarms, Sites and Performance pages use the
existing inventory/summary APIs and the new `/api/v1/performance` aggregation. Current
views poll every five seconds and chart views every fifteen seconds. Chart buckets
preserve missing observations; 15m–6h ranges use raw sample means and 24h–7d ranges
use retained duration-weighted hourly observations. A demo operator may close an alarm,
but that event does not change telemetry or claim that the device recovered.

## Verification observed

| Check | Result |
| --- | --- |
| `npm install --save-exact recharts@3.10.1` | Passed; 0 audited vulnerabilities |
| Backend test image, `pytest -q` | **90 passed** in 35.32s; two upstream Starlette/AnyIO deprecation notices |
| Backend test image, `ruff check .` and `ruff format --check .` | Passed; 51 files formatted |
| Frontend test image, `npm test` | **25 passed** across six test files |
| `npm run typecheck`, `npm run lint`, Prettier check | Passed |
| `docker compose up --build -d --wait --wait-timeout 180` | Passed; production Next.js build, five healthy long-running services, migration/seed exit 0 |
| `docker compose exec backend alembic current` and `alembic check` | `0004_authentication (head)`; no pending schema operations |

The local shell can compile and type-check, but its sandbox blocks Vite and the final
Next.js build worker with `spawn EPERM`. The Docker test and production images ran the
full test suites and production build successfully. The existing database volume and
synthetic history were preserved throughout verification.

```sh
docker compose --profile test build backend-tests frontend-tests
docker compose --profile test run --rm backend-tests pytest -q
docker compose --profile test run --rm backend-tests ruff check .
docker compose --profile test run --rm backend-tests ruff format --check .
docker compose --profile test run --rm frontend-tests npm test
docker compose up --build -d --wait --wait-timeout 180
docker compose ps -a
docker compose exec backend alembic current
docker compose exec backend alembic check
```

Live HTTP checks passed: an anonymous domain request returned 401, the read-only user
could read 64 devices but received 403 for an alarm mutation, and logout revoked the
session (subsequent request 401). The admin acknowledged an active synthetic alarm; the
record named `demo-admin`. Bounded performance returned 60 one-minute buckets for 1h;
the 7d view showed only 9 observed hourly buckets out of 168 requested, leaving the
other periods blank. Migration, seed and simulator health all remained ready.

Browser checks passed for admin login, Overview (64 devices, 232 interfaces), Devices
search/filter and device navigation, `CORE-SW-01` identity/interfaces/alarms/events/
incidents and five charts, Alarm console search/filter/sort and 140 historical records,
four Site cards, and eight Performance charts with site/device/range controls. The
read-only login displayed the same monitoring data and omitted the alarm action column.
The seven-day chart explicitly showed `9 / 168` buckets with observations and explained
that hourly interface error rates are unavailable. The admin session was restored.

**Phase 3 acceptance gate passed.** Phase 4 is authenticated SSE and live updates.
