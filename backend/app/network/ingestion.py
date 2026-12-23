from datetime import datetime, timedelta

from sqlalchemy import delete, insert, select, tuple_
from sqlalchemy.orm import Session

from app.network.alarm_rules import Condition, evaluate_conditions
from app.network.contracts import DeviceProfile, InterfaceProfile, ObservationBatch
from app.network.history import record_state, retain_previous_interval
from app.network.models import (
    Alarm,
    Device,
    DeviceMetric,
    Event,
    Incident,
    IncidentAffectedDevice,
    Interface,
    InterfaceMetric,
    SimulatorState,
)


def ingest_batch(
    session: Session,
    batch: ObservationBatch,
    devices: list[Device],
    interfaces: list[Interface],
    at: datetime,
    *,
    record_history: bool,
    incident: Incident | None = None,
    tick_seconds: int = 5,
) -> None:
    """Validate first; caller commits observations, history and transitions atomically."""
    batch = ObservationBatch.model_validate(batch.model_dump())
    expected_devices = {d.id for d in devices}
    expected_interfaces = {i.id for i in interfaces}
    if (
        len(batch.devices) != len(expected_devices)
        or {d.device_id for d in batch.devices} != expected_devices
    ):
        raise ValueError("Observation device IDs must match the inventory exactly")
    if (
        len(batch.interfaces) != len(expected_interfaces)
        or {i.interface_id for i in batch.interfaces} != expected_interfaces
    ):
        raise ValueError("Observation interface IDs must match the inventory exactly")
    if any(p.recorded_at != at for p in [*batch.devices, *batch.interfaces]):
        raise ValueError("Observation timestamps must match the current tick")
    if any(d.observed_at and d.observed_at >= at for d in devices):
        raise ValueError("Stale or duplicate observation batch")
    for device in devices:
        DeviceProfile.model_validate(device)
    ports = {i.id: i for i in interfaces}
    device_map = {d.id: d for d in devices}
    for sample in batch.interfaces:
        port = ports[sample.interface_id]
        if sample.errors < port.errors:
            raise ValueError("Interface error counters must be monotonic")
        expected_mbps = port.speed_mbps * sample.utilization_percent / 100
        if abs(sample.bandwidth_mbps - expected_mbps) > 0.02:
            raise ValueError("Interface bandwidth does not match its capacity and utilization")
        if sample.oper_state == "down" and sample.utilization_percent != 0:
            raise ValueError("Down interfaces cannot carry traffic")

    baseline, sites = retain_previous_interval(session, devices, interfaces, at, tick_seconds)
    affected = (
        set(
            session.scalars(
                select(IncidentAffectedDevice.device_id).where(
                    IncidentAffectedDevice.incident_id == incident.id
                )
            )
        )
        if incident
        else set()
    )
    active = {
        a.dedup_key: a for a in session.scalars(select(Alarm).where(Alarm.status == "active"))
    }
    # A manual closure must not discard the alarm's hysteresis for the very next tick.
    # If the condition has not cleared, evaluate_conditions will create a fresh alarm.
    previous_tick_at = devices[0].observed_at if devices else None
    operator_closed = (
        {
            a.dedup_key: a
            for a in session.scalars(
                select(Alarm).where(
                    Alarm.resolution_source == "operator",
                    Alarm.resolved_at > previous_tick_at,
                    Alarm.resolved_at <= at,
                )
            )
        }
        if previous_tick_at
        else {}
    )
    sample_ports = {p.interface_id: p for p in batch.interfaces}
    sample_devices = {d.device_id: d for d in batch.devices}
    wanted = {}
    for device in devices:
        sample = sample_devices[device.id]
        previous = {
            key: Condition(
                key, a.device_id, a.alarm_type, a.severity, a.category, a.message, a.interface_id
            )
            for key, a in {**operator_closed, **active}.items()
            if a.device_id == device.id
        }
        own_ports = [
            InterfaceProfile.model_validate(i) for i in interfaces if i.device_id == device.id
        ]
        conditions = evaluate_conditions(
            sample, device.hostname, device.device_type, own_ports, sample_ports, previous
        )
        wanted.update(conditions)
        if sample.status != "down":
            sample.status = "degraded" if conditions else "up"
            penalty = sum(
                {"critical": 40, "major": 20, "warning": 10, "info": 0}[c.severity]
                for c in conditions.values()
            )
            sample.health_score = round(max(0, 100 - penalty - (sample.cpu_percent or 0) / 50), 1)
        if baseline or device.status != sample.status:
            record_state(
                session,
                device,
                sites[device.site_id],
                at,
                None if baseline else device.status,
                sample.status,
                incident_id=incident.id if incident and device.id in affected else None,
            )
        for field, value in sample.model_dump(exclude={"device_id", "recorded_at"}).items():
            setattr(device, field, value)
        device.observed_at = at
        if sample.status != "down":
            device.last_seen = at

    for key, condition in wanted.items():
        device = device_map[condition.device_id]
        if key in active:
            active[key].last_updated = at
            active[key].message = condition.message
        else:
            incident_id = incident.id if incident and condition.device_id in affected else None
            session.add(
                Alarm(
                    device_id=condition.device_id,
                    interface_id=condition.interface_id,
                    incident_id=incident_id,
                    dedup_key=key,
                    severity=condition.severity,
                    category=condition.category,
                    alarm_type=condition.alarm_type,
                    message=condition.message,
                    site_id=device.site_id,
                    device_name=device.hostname,
                    site_name=sites[device.site_id].name,
                    first_seen=at,
                    last_updated=at,
                )
            )
            session.add(
                Event(
                    device_id=condition.device_id,
                    incident_id=incident_id,
                    event_type="alarm_raised",
                    site_id=device.site_id,
                    device_name=device.hostname,
                    site_name=sites[device.site_id].name,
                    interface_id=condition.interface_id,
                    severity=condition.severity,
                    message=condition.message,
                    occurred_at=at,
                )
            )
    for key, alarm in active.items():
        if key not in wanted:
            alarm.status = "resolved"
            alarm.resolved_at = at
            alarm.resolution_source = "recovery"
            alarm.last_updated = at
            session.add(
                Event(
                    device_id=alarm.device_id,
                    incident_id=alarm.incident_id,
                    event_type="alarm_recovered",
                    site_id=alarm.site_id,
                    device_name=alarm.device_name,
                    site_name=alarm.site_name,
                    interface_id=alarm.interface_id,
                    severity="info",
                    message=f"Recovered: {alarm.alarm_type.replace('_', ' ')} "
                    f"on device {alarm.device_id}.",
                    occurred_at=at,
                )
            )
    for sample in batch.interfaces:
        port = ports[sample.interface_id]
        if baseline or port.oper_state != sample.oper_state:
            device = device_map[port.device_id]
            record_state(
                session,
                device,
                sites[device.site_id],
                at,
                None if baseline else port.oper_state,
                sample.oper_state,
                port=port,
                incident_id=incident.id if incident and device.id in affected else None,
            )
        port.oper_state = sample.oper_state
        port.errors = sample.errors
        port.utilization_percent = sample.utilization_percent
        port.observed_at = at
    if record_history:
        session.execute(insert(DeviceMetric), [d.model_dump() for d in batch.devices])
        session.execute(insert(InterfaceMetric), [i.model_dump() for i in batch.interfaces])
    session.flush()
    if incident:
        related = list(session.scalars(select(Alarm).where(Alarm.incident_id == incident.id)))
        if related:
            first_detection = incident.detected_at is None
            incident.detected_at = min(a.first_seen for a in related)
            rank = {"info": 0, "warning": 1, "major": 2, "critical": 3}
            incident.severity = max(
                [incident.severity, *(a.severity for a in related)], key=rank.get
            )
            if first_detection:
                session.add(
                    Event(
                        device_id=incident.device_id,
                        incident_id=incident.id,
                        event_type="incident_detected",
                        severity=incident.severity,
                        occurred_at=at,
                        message="Incident detected by its first correlated threshold alarm.",
                    )
                )


def prune_history(session: Session, state: SimulatorState, at: datetime) -> None:
    """Bounded deletes, timestamp-indexed, keeping active alarms/incident context."""
    if state.last_cleanup_at and at - state.last_cleanup_at < timedelta(minutes=5):
        return
    cutoff = at - timedelta(hours=state.retention_hours)
    for model, entity in (
        (DeviceMetric, DeviceMetric.device_id),
        (InterfaceMetric, InterfaceMetric.interface_id),
    ):
        old = select(entity, model.recorded_at).where(model.recorded_at < cutoff).limit(10000)
        session.execute(delete(model).where(tuple_(entity, model.recorded_at).in_(old)))
    # Event/alarm/incident audit records are kept for this phase; metric volume is bounded.
    state.last_cleanup_at = at
