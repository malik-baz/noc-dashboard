# Phase 4 delivery and verification

## Scope

Phase 4 adds a single authenticated SSE connection per signed-in browser tab. The
simulator publishes a small Redis Pub/Sub hint only after a successful PostgreSQL tick
commit. Admin alarm acknowledgment/closure publishes after its audit transaction commits.
Hints contain only `tick` or `alarm`; the browser refetches its existing authorized APIs
for current values. No synthetic metrics, credentials or SQL are sent through Pub/Sub.

`GET /api/v1/live` requires a valid session. It subscribes before sending a `snapshot`
event so changes racing the first API fetch are queued. Subsequent `change` events and
15-second heartbeats keep one stream current. Authentication uses a short-lived database
session before the stream opens, then checks revocation/expiry on each heartbeat. The fixed
Next.js proxy streams this response without buffering and closes
cleanly if the upstream API restarts. EventSource reconnects and receives a fresh snapshot;
there is no misleading claim of durable Pub/Sub replay. Visible views poll at their original
5/15-second cadence during disconnection and use a 60-second safety refresh when connected.
The header shows LIVE or RECONNECTING. An unavailable notification broker never rolls back
committed telemetry.

No database migration or new service was required; Phase 3 history and volumes remain intact.
Topology and admin incident scenarios remain Phase 5 and 6 work.

## Verification observed

| Check | Result |
| --- | --- |
| Backend `pytest -q` in Docker test image | 92 passed; two upstream Starlette/AnyIO deprecation notices |
| Backend `ruff check .` and `ruff format --check .` | Passed; 54 files formatted |
| Frontend `npm test` in Docker test image | 28 passed across 7 files |
| Frontend `npm run typecheck`, `npm run lint`, Prettier check | Passed |
| `docker compose up --build -d --wait --wait-timeout 180` | Production Next.js build passed; five long-running services healthy; migration/seed exited 0 |
| `GET /health/ready` | Ready, version 0.4.0, phase 4, all dependency checks healthy |
| Anonymous `GET /api/v1/live` | HTTP 401; session required |
| `docker compose exec backend alembic check` | No pending schema operations |

In the browser, the overview showed LIVE and its observation timestamp and metrics advanced
without manual refresh. During a scheduled synthetic high-CPU incident, the same open page
changed from 64 up / 0 degraded / 0 active alarms to 63 up / 1 degraded / 1 major alarm;
the CORE-SW-01 alarm and status events appeared in its feed. Restarting the backend forced
the SSE connection to close; the
browser reconnected, received a snapshot and returned to LIVE. After hardening the proxy's
stream close, a second restart produced no frontend runtime error. Temporarily stopping
Redis changed the badge to RECONNECTING; the observation timestamp continued to advance
through polling while the simulator kept committing. Restarting Redis restored LIVE and
refetched the latest snapshot. Redis and all application services were restored healthy.

Backend tests cover session revocation, bounded SSE frames, notification failure without
data loss, and post-commit alarm notifications. Frontend tests cover the stream proxy,
interrupted upstream handling and LiveProvider snapshot/change/heartbeat/expiry behavior.

**Phase 4 acceptance gate passed.** The next phase is the network topology visualization.
