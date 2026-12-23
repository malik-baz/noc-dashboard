# Phase 6 — Demo controls and correlated incident propagation

## Implemented scope

- Admin-only Demo controls page with WAN Outage, Core Switch Failure, High CPU,
  Packet Loss, Normal Operations and Reset Environment.
- Additional AP-failure and site-outage scenarios use the same mechanism.
- Fixed, validated scenario catalog; no user-supplied targets or commands.
- Stored site/topology dependency scope, one active incident at a time, a 15-minute
  impairment timeout, and durable operator mode that pauses scheduled faults.
- Commands and simulator ticks share the singleton row lock. A command records a
  complete observation batch, history, correlated alarms and events in one transaction;
  it publishes the existing SSE invalidation hint after commit.
- Reset restores healthy readings through normal ingestion and alarm recovery while
  preserving historical metrics, incident scope, audit events and error counters.
- Topology nodes and incident-affected endpoint links reflect current status.
- No Phase 7 or AI implementation.

## Verification

The final backend suite passed all 102 tests. A stale Phase 5 assertion was corrected;
the health/migration rerun also passed all 12 tests. Scenario
tests cover all six fault types, exact affected-device counts, unaffected sites, critical
and major alarms, telemetry/null semantics, topology status, immediate metric history,
duplicate action rejection, persisted operator state, repeatable reset, automatic recovery,
read-only/anonymous rejection, CSRF/origin restrictions, and invalid request bodies.

| Check | Result |
| --- | --- |
| Backend pytest | 102 tests passed; two existing upstream deprecation warnings |
| Frontend Vitest | 32 tests passed in 9 files |
| Frontend TypeScript and ESLint | Passed |
| Backend Ruff | Passed |
| Changed frontend files Prettier | Passed |
| Production Compose build/start | Passed, including optimized `/demo` route |
| Migration | `0006_demo_mode` applied; upgrade/default/downgrade tested |
| `alembic check` | No new upgrade operations detected |
| Services | Frontend, backend, PostgreSQL, Redis and simulator healthy; seed/migrate exited 0 |

Commands included `docker compose up --build -d --wait --wait-timeout 180`,
`docker compose run --rm --no-deps -v C:/projects/noc-demo/backend:/app backend-tests pytest -q`,
the targeted pytest rerun, Ruff check/format, `npm test`, `npm run typecheck`, `npm run lint`,
Prettier check, `docker compose ps -a`, and `docker compose exec -T backend alembic check`.
Local Vitest initially hit the Windows sandbox child-process restriction; the authorized
rerun outside that sandbox passed. Two existing upstream Starlette/AnyIO deprecation
warnings remain.

## Browser WAN walkthrough

Verified against the deployed production build on September 15, 2026:

1. Signed in as the seeded admin and selected Demo controls.
2. Normal Operations recovered a scheduled AP outage and entered operator mode.
3. Trigger WAN Outage created incident 257. EDGE-RTR-RUH-01 became down (100% loss,
   absent CPU/latency, zero bandwidth). Fifteen other Riyadh devices became degraded
   with approximately 140 ms latency and 6% loss.
4. The already-open topology updated without a reload: Riyadh showed 31 alarms and
   approximately 65% health; the other sites retained zero alarms and about 99% health.
   Nodes and endpoint links changed to red/amber. The alarm console displayed the
   root reachability alarm and downstream packet-loss/latency alarms.
5. Normal Operations restored the router and downstream devices. The same open topology
   returned to healthy colors and zero alarms at all sites without a reload. Demo controls
   showed no active incident and reported that recovery was recorded.
6. The overview confirmed 64 devices up, zero degraded/down devices, zero active alarms,
   a retained WAN recovery event, and incident 257 marked resolved.

Scenario effects are illustrative site/path dependency models, not a routing-protocol
emulator or physical port simulation. Targets are fixed for repeatable demonstrations.
Normal Operations and Reset Environment deliberately have identical recovery semantics.
Operator mode persists; this version has no UI toggle back to scheduled faults.

Phase 6 acceptance passed. The next requested phase may add controlled read-only AI tools.
