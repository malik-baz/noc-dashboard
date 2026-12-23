# Management Reporting — Phase 2 readiness update

The data-preservation update is implemented. Management Reporting itself is a future
phase. No Reports UI, PDF/CSV export, AI reporting tools, management dashboard or full
reporting service was added. Phase 3 has not started.

## Inspection findings

| Reporting need | Phase 2 evidence | Gap and minimal correction |
| --- | --- | --- |
| Alarm counts/severity, first seen, recovery, active/resolved, recurrence | Persistent alarm rows with severity, deduplication key, first/last/resolved timestamps | Existing history was adequate; added immutable site/device label snapshots for future attribution |
| Incident count, frequency, start/end, duration, related alarms/events | Incidents with kind, device, start/impairment-end/end; alarm/event incident FKs | Added first alarm detection time, peak observed severity, cause/impact/resolution/follow-up context and affected-device/site association |
| Device/network/site availability and downtime | Device status samples and human-readable state events | Raw samples can miss short outages and expire; added typed transitions plus explicit collection coverage |
| Downtime onset/recovery | First/last alarms and device status messages | Added previous/current state timestamps; no message parsing, no assumption that a collector gap is uptime or downtime |
| Interface availability | Raw operational samples; current admin state | Added typed interface transitions including admin state and hourly eligible/excluded duration |
| Historical health, CPU, memory, latency, loss, bandwidth | Raw device/interface metrics with UTC timestamps | Default 24-hour cleanup prevented weekly/monthly comparisons; hourly sufficient statistics now survive raw cleanup |
| Affected devices/sites and top problem entities | Single incident device ID and current inventory joins | Added incident-to-device association with site/name snapshots; multiple affected devices can be represented later |
| MTTR | Incident start/end and alarm recovery | Added detection time and typed downtime transitions; definitions and censored gaps must remain explicit |
| Report evidence survives inventory deletion | Historical FKs used cascading deletes | Audit/summary references now restrict hard deletion; introduce archival inventory lifecycle before allowing deletion |

## What changed

Migration **`0003_reporting_history`** extends the existing database in place:

- `collection_windows`: start and last confirmed observation time of each contiguous
  collection window. Time outside these windows is unknown.
- `device_hourly`: per-device/site/UTC-hour observed, up, degraded, down and unknown
  seconds; metric weighted sums, valid seconds, minima and maxima. Includes health, CPU,
  memory, temperature, latency, packet loss and bandwidth.
- `interface_hourly`: per-interface/site/hour status seconds and utilization/bandwidth
  statistics. Administratively shut ports accumulate excluded seconds instead of downtime.
- `incident_affected_devices`: incident/device association with site, hostname and site
  name captured when the association is observed. Supports more than one affected device.
- `events`: optional typed previous/current state, interface/admin state and site/name
  snapshots. Legacy events retain null typed fields.
- `alarms`: site/device name snapshots on newly raised alarms.
- `incidents`: detection time, peak severity, probable cause, impact, resolution and
  follow-up actions. Existing start/end and related alarm/event records are retained.

The history writer runs inside the existing simulator transaction, after input validation
and before snapshots are overwritten. It requires no additional service, worker, library
or queue. Raw metric retention and dashboard endpoints continue to work. Existing read-only
event/alarm/incident responses expose the added scalar context; no reporting endpoints exist.

Seeding is unchanged and remains idempotent. The new evidence tables start empty; synthetic
history is accumulated only by actual ticks. No demonstration history is generated when
a future report is requested.

## Measurement semantics for future backend calculations

Treat all time ranges as half-open **[start, end)** with UTC storage and an explicit display
timezone. Capture one consistent observation cutoff for a report and its comparison period.

### Coverage and availability

Between consecutive valid observations, use the preceding observed state/value until the
next observation. This is a declared sampling estimate, not packet-by-packet knowledge.
Intervals greater than `max(30 seconds, 3 × configured tick seconds)` break coverage; the
entire interval is unknown. The next tick establishes fresh device/interface baselines
without claiming a recovery happened at any particular point within the gap. Normal
sampling jitter within that bound is covered using the same interpolation rule.

The first post-upgrade tick opens a zero-duration window. A following tick establishes
duration. Never extend the latest recorded state into future time, treat missing samples
as healthy, or give an empty history 100% availability. Reports must expose covered,
unknown and excluded durations and flag incomplete coverage. Before the first observation,
inventory existence alone is not monitoring coverage.

Future deterministic definitions:

- **Device availability** = `(up_seconds + degraded_seconds) / known_state_seconds × 100`.
  Here degraded still means reachable. Unknown states and unobserved gaps are outside
  that denominator and disclosed separately. Zero denominator yields unavailable/null.
- **Site/network availability** = the same calculation over device-seconds in the selected
  scope. This is a device-weighted reachability KPI, not proof of application or end-to-end
  service availability. Do not average already-rounded percentages.
- **Device downtime** = down-state intervals intersected with the requested period and
  collection coverage. Typed events provide observed down/recovery boundaries at tick
  precision, even for an outage that falls between raw history samples.
- **Total downtime** = sum of device downtime, explicitly labeled device-time. Concurrent
  outages can exceed wall-clock period length. A future site-outage wall-time KPI needs
  a separate union/impact definition, not the same sum with a different label.
- **Interface availability** = operationally up time divided by known operational time
  while administratively up. Reserved/admin-down ports are excluded, not failed.
- **Health/performance means** = summed `weighted_sum` divided by summed valid `seconds`
  for that metric. Missing CPU during unreachability contributes no CPU duration; a real
  CPU reading of zero contributes normally. Health and loss still record actual down-state
  values. Historical site/network health is aggregated from scoped device history.

Availability/downtime for arbitrary sub-hour ranges can be reconstructed from typed state
events clipped to collection windows. Hourly counters are sufficient for whole-hour
totals and trends. Performance values cannot be exactly clipped within an old hourly
bucket after its raw samples have expired: use raw boundary evidence when retained, or
report an explicitly hour-aligned effective range/partial-period limitation. Do not prorate
an hourly average and present it as exact sub-hour evidence.

### Incidents, recurrence and MTTR

`started_at` is actual synthetic impairment onset. `impairment_ends_at` is its scheduled
end; it is not proof of observed recovery. The engine records `impairment_ended` at the
tick where normal-target observations resume, including after a collector pause.
`detected_at` is the earliest correlated alarm's first-seen time. `ended_at` remains the
actual tick where all related alarms are resolved. Peak severity is derived from related
alarms, never from AI. Before detection, `info` means no warning/major/critical evidence yet.

Incident timelines retain onset → alarm/detection → device/interface changes → impairment
removal → alarm recovery → incident resolution as events occur. Automatic simulator context
is explicitly synthetic. Cause/impact and recommended follow-up text are captured at onset;
resolution text appears only after actual observed recovery. No WAN/downstream timeline
is invented: current faults affect one device; Phase 6 must record real synthetic
propagation and add each affected device to the association table.

- **Mean time to resolve**: mean `ended_at - detected_at` for resolved incidents with both
  timestamps, using a declared cohort (for example incidents resolved during the period).
- **Mean time to recover**: mean observed down → reachable interval, excluding or marking
  intervals with missing boundaries/collector gaps. Keep this separate from resolution MTTR.
- **Incident duration**: `ended_at - started_at`; active incidents use the report cutoff
  and are labeled ongoing. Do not substitute the scheduled impairment end for resolution.
- **Incident frequency/recurrence**: count unique incident IDs, group by kind/affected
  device/site; repeated alarm checks update one alarm, while later recurrences have new IDs
  sharing a deduplication key.
- **Historical active/resolved counts**: evaluate first-seen/start and resolved/end timestamps
  against the report cutoff. Current `status` is insufficient for a past-period report.
- **Severity at a past cutoff**: use correlated alarms observed by that cutoff, not a later
  lifetime peak. Count critical/major incidents once each, not once per affected device.
- **Top problem entities**: deterministic rankings from downtime, incident/alarms frequency,
  severity and performance breaches, with documented tie-breaks. Distinct affected-device
  and affected-site counts come from scoped historical associations, not AI text.

Current inventory/site assignment and admin state are not editable through Phase 2 APIs.
Snapshots preserve already written names and scope. Before enabling inventory moves,
admin-state changes, retirement or deletion, record their effective-time transitions and
end the old entity's coverage. A mutable current-inventory join must never relabel history.

## Retention and migration limits

Raw histories keep the existing configurable default 24-hour retention. Hourly aggregates,
coverage windows, typed events, alarms and incidents currently have **no automatic deletion**.
For 64 devices/232 interfaces, hourly storage is at most 7,104 rows/day while continuously
observed, approximately 2.6 million rows/year. Add archive/partition policies before long
deployments. Any eventual retention must cover the longest report **and its comparison
period**; last 30 days versus previous 30 days needs at least 60 days plus boundary margin.

The migration derives older incident severity and detection only from existing correlated
alarms. It does not rewrite original timestamps/messages, guess historical site assignment,
parse state from prose, backfill deleted samples, or populate old narratives. Legacy scope,
coverage and typed transitions stay absent. An active legacy incident receives an affected
device snapshot when the updated simulator next observes it, not retroactively at onset.
Reports covering earlier data must disclose which KPIs lack evidence. New installations
and post-update history accumulate the complete current evidence model going forward.

## Future report architecture — Phase 11

```mermaid
flowchart TD
    History[Simulator / Database History] --> Service[Reporting Service]
    Page[Reports page: type, period, scope] --> Service
    Chat[Chatbot: validated reporting tool call] --> Service
    Service --> KPI[Deterministic backend KPI calculations]
    KPI --> Dataset[Structured report dataset + coverage + provenance]
    Dataset --> Summary[Optional AI executive summary]
    Dataset --> Preview[Report preview]
    Summary --> Preview
    Preview --> Export[PDF / CSV / print-friendly output]
```

Both entry points call one service and consume the **same structured dataset**. Planned
types: Executive Network Summary, Daily NOC, Weekly NOC, Incident, Site Health, Network
Availability, Alarm Trend and Performance. Planned ranges: last 24 hours, 7 days, 30 days,
and custom; scopes: network, site, device and incident as appropriate. Comparisons explicitly
carry both requested/effective ranges, equal-duration rules and coverage.

The dataset should include report type, scope, timezone, period, cutoff, definition version,
source IDs, coverage, deterministic KPIs, major incidents, trends and ranking inputs.
Charts, exports and AI must reuse its values. The LLM may summarize, explain, prioritize,
and suggest actions grounded in these facts and RAG runbooks; it must never generate KPI
numbers, execute SQL/code, or create incident evidence. Missing evidence stays unavailable.

Planned controlled tools (not implemented):

- `get_management_kpis(time_range, site=None)`
- `get_availability_summary(time_range, site=None)`
- `get_incident_statistics(time_range, site=None)`
- `get_major_incidents(time_range, site=None)`
- `get_alarm_statistics(time_range, site=None)`
- `get_site_health_summary(time_range)`
- `get_network_trends(time_range)`
- `compare_reporting_periods(current_range, previous_range)`
- `generate_report_dataset(report_type, filters)`

Validate tool names, ranges, scope IDs and result sizes in backend code. Apply the same
Phase 3 authorization to dashboard and chatbot requests. Natural-language questions such
as “today's report,” “Jeddah this week,” “this incident,” or “compare with last week” resolve
to explicit validated filters. Ask for clarification only when context/timezone cannot
resolve them. Preview/export and AI narrative remain entirely future work.

## Verification and operating result

**84 backend tests passed**, including 10 new reporting-history/migration tests. The new
tests cover short outages missed by raw sampling, preserved history after raw retention,
unknown collector gaps, hour-boundary splitting and unequal-duration weighting, restart
deduplication, excluded interfaces, zero versus missing metrics, transaction rollback,
incident detection/severity/scope/timeline/recovery, recurrence, protected audit references,
and legacy migration upgrade/downgrade/re-upgrade. Tests use isolated rollback-only schemas.
An existing retention test now verifies preservation of original event IDs while allowing
new gap/baseline events; the shared database fixture moved to `tests/conftest.py`.

Applied the migration to the existing demo with no volume reset. Only backend/simulator
images were updated; frontend, Redis and PostgreSQL services were retained. The running
API and existing same-origin frontend proxy returned 64 devices, 232 interfaces and a
running simulator with its existing sequence above 4,600, demonstrating checkpoint retention.
Full tests include `alembic upgrade head` repeatability and `alembic check` model agreement.
The two pre-existing Starlette test-client deprecation notices remain non-blocking.

Final checks: Ruff lint and formatting both passed (44 Python files). All five services
were healthy, with migration and seed exiting 0. Live database inspection found 64 device
hourly rows, 232 interface hourly rows, and 56 retained incidents. Coverage ran from
09:29:29 to 09:35:07 UTC; device 1 retained 337.858874 observed seconds with matching valid
CPU duration. This confirms the updated process writes reporting evidence during normal
operation while preserving earlier incident records.

Commands used, from the repository root:

```sh
docker compose build backend migrate seed simulator
docker compose stop simulator
docker compose up --no-build -d --wait --wait-timeout 180 backend simulator
docker compose --profile test run --build --rm --no-deps backend-tests
docker compose --profile test run --rm --no-deps backend-tests ruff check .
docker compose --profile test run --rm --no-deps backend-tests ruff format --check .
```

New implementation files are `backend/app/network/history.py`, migration
`0003_reporting_history_preserve_management_reporting_evidence.py`, and
`tests/test_reporting_history.py` / `tests/test_reporting_migration.py`. Models, ingestion,
simulator engine, response schemas, model registration and readiness revision were extended.
No frontend, dependency, seed inventory or Compose topology changes were needed.

**Readiness:** suitable for future deterministic management reporting on newly accumulated
history, with coverage and precision limits above. Before Phase 3, preserve these historical
contracts while adding authentication. Before reporting UI/export work, implement and test
the shared KPI service, cutoff/cohort rules, scope authorization and boundary handling.
No automatic move to Phase 3 is part of this update.
