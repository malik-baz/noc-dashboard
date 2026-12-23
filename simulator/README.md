# Synthetic simulator

The dedicated `simulator` Compose service runs `python -m app.simulation.runner` from the
shared backend image. Source code lives in `backend/app/simulation` so the simulator and
API share contracts and database models without a second package or HTTP microservice.

- `seed.py`: transactionally creates 4 sites, 64 devices and 232 interfaces; reruns preserve data.
- `source.py`: `SyntheticSimulator`, a pure, deterministic `TelemetrySource` implementation.
- `engine.py`: database row lock, due-time guard, persisted sequence and fault lifecycle.
- `runner.py`: transaction boundary, bounded retry, graceful shutdown and health heartbeat.
- `healthcheck.py`: fails when the last committed tick is older than max(30s, 3 tick intervals).
- `../backend/app/network/contracts.py`: typed source profiles and normalized observations.
- `../backend/app/network/ingestion.py`: validation, snapshot/history persistence and transitions.
- `../backend/app/network/alarm_rules.py`: thresholds, hysteresis and recovery.
- `../backend/app/network/history.py`: collection coverage, hourly sufficient statistics
  and typed device/interface state events for future management reports.

## Run

```sh
docker compose up --build
docker compose logs --tail=100 simulator
docker compose stop simulator
docker compose start simulator
```

No target address is contacted. Device metadata uses private IPv4 addresses only. The
runner talks only to the local Compose database; telemetry generation performs no I/O.
The service has no published ports and exposes no scenario/reset endpoint.

Every tick reads the previous snapshots and derives deterministic noise from persisted
seed, sequence and entity ID. Rates scale with configured tick duration. The collector
reuses prior observations after restart, with no retroactive samples for time stopped.
Current state updates every 5 seconds by default; history is stored at most every 15
seconds. All records for a tick commit atomically. A failed commit leaves the prior
checkpoint and heartbeat unchanged.

The seed uses a schema-scoped advisory lock. Ticks use a singleton row lock plus persisted
due time to prevent competing processes from advancing the same tick. The supported
Compose deployment has exactly one simulator replica.

## Automatic faults

The first fault begins five minutes after the initial observation. The schedule rotates
high CPU (CORE-SW-01), packet loss (EDGE-RTR-RUH-01), interface down (DIST-SW-RUH-01),
unreachable AP (AP-RUH-01), high memory (FW-RUH-01), temperature (DIST-SW-JED-01), and
latency (EDGE-RTR-JED-01). An impairment lasts 90 seconds, followed by gradual recovery;
the incident closes only after its alarms resolve. A quiet interval follows recovery.

Set `SIMULATOR_INCIDENTS=false` in `.env` and recreate with `docker compose up -d` to
prevent new faults. Existing faults complete recovery. `SIMULATOR_SEED` applies only to
new environments; existing checkpoints are never reset by seed reruns. See the root README
for all cadence/retention settings and their validated ranges.

Phase 6 will add authenticated operator controls and propagated WAN/core/site scenarios.
Current automatic faults affect one device. Connection hints are inventory metadata and
are not used to fabricate dependency propagation yet.

## History and future collectors

Source profiles and observation batches contain no database sessions, queries, passwords,
HTTP clients or browser state. Ingestion validates inventory membership, timestamp
freshness, units/ranges, monotonic errors and traffic against port capacity. The current
configuration and batch contract accept only `synthetic`. Future authorized adapters
would explicitly extend that policy and implement `TelemetrySource`; dashboard APIs can
continue using the same persisted observation model.

History uses `(entity_id, recorded_at)` primary keys and a time index. Bounded retention
runs every five minutes; no history is backfilled. Audit events/alarms/incidents are kept
in this phase. Hourly duration-weighted metrics, collection windows and state transitions
are now retained independently of raw samples. No pre-upgrade coverage is invented.
Future TimescaleDB partitioning can be introduced without coupling collection to charts.
See [the reporting design](../docs/REPORTING_READINESS.md) for measurement semantics,
incident context, gaps and precision limits.

Run the backend suite for deterministic fault, hysteresis, recovery, API, retention and
PostgreSQL transaction tests. Integration tests use rollback-only schemas, not the running
demo inventory.
