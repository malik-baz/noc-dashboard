from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.network.contracts import (
    DeviceObservation,
    DeviceProfile,
    InterfaceObservation,
    InterfaceProfile,
    TelemetrySource,
)
from app.network.ingestion import ingest_batch, prune_history
from app.network.models import (
    Alarm,
    Device,
    Event,
    Incident,
    IncidentAffectedDevice,
    Interface,
    SimulatorState,
    Site,
)
from app.simulation.scenarios import incident_fault

FAULT_SCHEDULE = (
    ("high_cpu", 51),
    ("packet_loss", 1),
    ("interface_down", 3),
    ("device_unreachable", 9),
    ("high_memory", 8),
    ("high_temperature", 19),
    ("high_latency", 17),
)


def tick(
    session: Session,
    source: TelemetrySource,
    settings: Settings,
    at: datetime,
    *,
    force: bool = False,
    reset: bool = False,
) -> bool:
    # Row locking plus a persisted due time prevents duplicate collectors advancing the clock.
    state = session.scalar(
        select(SimulatorState).where(SimulatorState.id == 1).with_for_update(skip_locked=True)
    )
    if state is None:
        return False
    if state.last_tick_at and at <= state.last_tick_at:
        return False
    if (
        not force
        and state.last_tick_at
        and at - state.last_tick_at < timedelta(seconds=settings.simulator_tick_seconds)
    ):
        return False
    state.tick_seconds = settings.simulator_tick_seconds
    state.history_seconds = settings.metric_history_seconds
    state.retention_hours = settings.metric_retention_hours
    state.automatic_incidents = settings.simulator_incidents and not state.demo_mode
    if state.next_incident_at is None:
        state.next_incident_at = at + timedelta(seconds=settings.incident_interval_seconds)
    incident = session.scalar(
        select(Incident).where(Incident.status == "active").order_by(Incident.id)
    )
    devices = list(session.scalars(select(Device).order_by(Device.id)))
    interfaces = list(session.scalars(select(Interface).order_by(Interface.id)))
    if not devices or not interfaces:
        raise ValueError("Seed inventory before starting the simulator")
    if state.automatic_incidents and incident is None and at >= state.next_incident_at:
        kind, device_id = FAULT_SCHEDULE[state.incident_count % len(FAULT_SCHEDULE)]
        hostname = next(d.hostname for d in devices if d.id == device_id)
        incident = Incident(
            device_id=device_id,
            kind=kind,
            status="active",
            title=f"Synthetic {kind.replace('_', ' ')} on {hostname}",
            started_at=at,
            impairment_ends_at=at + timedelta(seconds=settings.incident_duration_seconds),
            probable_cause=f"Simulator injected a synthetic {kind.replace('_', ' ')} impairment.",
            impact=f"Synthetic {kind.replace('_', ' ')} on {hostname}; no real network impact.",
            follow_up_actions=[
                "Review the related alarm and metric history for recurrence.",
                "Validate stable recovery before closing the operator review.",
            ],
        )
        session.add(incident)
        session.flush()
        session.add(
            Event(
                device_id=device_id,
                incident_id=incident.id,
                event_type="incident_started",
                severity="warning",
                message=incident.title,
                occurred_at=at,
            )
        )
        state.incident_count += 1
    if incident and session.get(IncidentAffectedDevice, (incident.id, incident.device_id)) is None:
        device = next(d for d in devices if d.id == incident.device_id)
        site = session.get(Site, device.site_id)
        session.add(
            IncidentAffectedDevice(
                incident_id=incident.id,
                device_id=device.id,
                site_id=site.id,
                device_name=device.hostname,
                site_name=site.name,
                first_observed_at=at,
            )
        )
        session.flush()
    if (
        incident
        and at >= incident.impairment_ends_at
        and (state.last_tick_at is None or state.last_tick_at < incident.impairment_ends_at)
    ):
        session.add(
            Event(
                device_id=incident.device_id,
                incident_id=incident.id,
                event_type="impairment_ended",
                severity="info",
                occurred_at=at,
                message="Synthetic impairment removed; recovery observations begin at this tick.",
            )
        )
    fault = (
        incident_fault(session, incident, immediate=force)
        if (incident and at < incident.impairment_ends_at)
        else None
    )

    previous_devices = {}
    for device in devices:
        if device.observed_at:
            fields = {
                field: getattr(device, field)
                for field in DeviceObservation.model_fields
                if field not in ("device_id", "recorded_at")
            }
            previous_devices[device.id] = DeviceObservation(
                device_id=device.id, recorded_at=device.observed_at, **fields
            )
    previous_interfaces = {
        i.id: InterfaceObservation(
            interface_id=i.id,
            recorded_at=i.observed_at,
            utilization_percent=i.utilization_percent,
            errors=i.errors,
            oper_state=i.oper_state,
            bandwidth_mbps=round(i.speed_mbps * i.utilization_percent / 100, 2),
        )
        for i in interfaces
        if i.observed_at
    }
    batch = source.collect(
        [DeviceProfile.model_validate(d) for d in devices],
        [InterfaceProfile.model_validate(i) for i in interfaces],
        {} if reset else previous_devices,
        previous_interfaces,
        seed=state.seed,
        sequence=state.sequence + 1,
        at=at,
        seconds=state.tick_seconds,
        fault=fault,
    )
    if reset:
        # Keep counter/uptime continuity. Reset removes impairments, not retained evidence.
        for sample in batch.devices:
            previous = previous_devices.get(sample.device_id)
            if previous:
                sample.uptime_seconds = previous.uptime_seconds + state.tick_seconds
    record_history = (
        force
        or state.last_history_at is None
        or (at - state.last_history_at >= timedelta(seconds=state.history_seconds))
    )
    ingest_batch(
        session,
        batch,
        devices,
        interfaces,
        at,
        record_history=record_history,
        incident=incident,
        tick_seconds=state.tick_seconds,
    )
    if record_history:
        state.last_history_at = at
    if incident and at >= incident.impairment_ends_at:
        active_alarms = session.scalar(
            select(func.count())
            .select_from(Alarm)
            .where(Alarm.incident_id == incident.id, Alarm.status == "active")
        )
        if active_alarms == 0:
            incident.status = "resolved"
            incident.ended_at = at
            incident.resolution = "Synthetic impairment ended; no related active alarms remain."
            state.next_incident_at = at + timedelta(seconds=settings.incident_interval_seconds)
            session.add(
                Event(
                    device_id=incident.device_id,
                    incident_id=incident.id,
                    event_type="incident_recovered",
                    severity="info",
                    message=f"Recovered: {incident.title}",
                    occurred_at=at,
                )
            )
    state.sequence += 1
    state.last_tick_at = at
    prune_history(session, state, at)
    session.flush()
    return True
