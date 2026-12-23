# Phase 5 delivery and verification

## Scope

Phase 5 adds the `topology_links` table and migration `0005_topology_links`. The migration
preserves existing telemetry and inserts 94 deterministic fictional relationships for the
64-device inventory: WAN, peer, routed uplink, security, access, and wireless links. Each
pair is unique and canonically ordered. Foreign keys prevent relationships to unknown
devices, and fixed check constraints bound link types.

`GET /api/v1/topology` requires an authenticated session and returns stored relationships,
current device health/status, observation time, and site summaries. An optional validated
`site_id` returns the site's 16 nodes and 22 internal links; cross-site links appear only in
the all-site view. The browser cannot submit arbitrary graph queries or connectivity.

The Next.js page renders a responsive, scrollable SVG grouped by site. Device borders and
indicators use the shared up/degraded/down/unknown colors. Synthetic WAN paths are distinct
from internal links. Users can focus one site, filter device type, search hostnames, inspect
link descriptions, and follow every node to the existing device-detail page. The existing
Phase 4 SSE invalidation refreshes topology state after simulator ticks.

## Verification observed

| Check | Result |
| --- | --- |
| Backend `pytest -q` in Docker test image | 94 passed; two upstream Starlette/AnyIO deprecation notices |
| Frontend `npm test` in Docker test image | 29 passed across 8 files |
| Frontend `npm run typecheck` and `npm run lint` | Passed |
| Production `docker compose up --build -d --wait --wait-timeout 180` | Passed; `/topology` included in optimized Next.js routes |
| Migration | `0005_topology_links` applied before the idempotent seed; existing database volume retained |
| Schema drift | `alembic check` reported no new upgrade operations |
| Runtime health | Frontend, backend, PostgreSQL, Redis, and simulator healthy; migration and seed jobs exited 0 |
| Readiness | Version `0.5.0`, Phase 5, API/PostgreSQL/pgvector/schema/Redis all healthy |

Backend tests verify inventory link counts, all six link classes, site scoping, invalid-site
responses and reversible migration behavior. Frontend tests verify the graph summary,
status-aware device link, and search filtering.

Browser checks displayed all four site groups with 64 nodes and 94 links. During a live
Jeddah high-latency incident, the affected router and site rendered degraded while the other
sites remained healthy. Hostname search reduced the view to one node and no invented links;
site focus returned 16 Jeddah nodes and 22 internal links. After the final production build,
the graph exposed device nodes as accessible links; selecting CORE-SW-01 opened
`/devices/51` with its current telemetry and operational history. The topology observation
advanced from 04:29:12 to 04:29:17 without a page reload, confirming live refresh.

**Phase 5 acceptance gate passed.** Phase 6 is admin demo scenarios and realistic incident
propagation.
