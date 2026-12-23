from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.network.models import Alarm, Device, Event, Incident, Interface, SimulatorState, Site
from app.network.schemas import EventRead, IncidentRead, NetworkSummary, SimulatorRead, SiteRead


def require_device(session: Session, device_id: int) -> Device:
    device = session.get(Device, device_id)
    if device is None:
        raise HTTPException(404, "Device not found")
    return device


def simulator_status(session: Session, at: datetime | None = None) -> SimulatorRead:
    state = session.get(SimulatorState, 1)
    if state is None:
        raise HTTPException(503, "Synthetic inventory has not been initialized")
    at = at or datetime.now(UTC)
    age = (at - state.last_tick_at).total_seconds() if state.last_tick_at else None
    status = (
        "waiting"
        if age is None
        else "running"
        if 0 <= age <= max(30, state.tick_seconds * 3)
        else "stale"
    )
    return SimulatorRead(
        status=status,
        sequence=state.sequence,
        seed=state.seed,
        last_tick_at=state.last_tick_at,
        age_seconds=round(age, 2) if age is not None else None,
        tick_seconds=state.tick_seconds,
        history_seconds=state.history_seconds,
        retention_hours=state.retention_hours,
        automatic_incidents=state.automatic_incidents,
    )


def average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def site_summaries(
    session: Session, devices: list[Device] | None = None, alarms: list[Alarm] | None = None
) -> list[SiteRead]:
    devices = devices if devices is not None else list(session.scalars(select(Device)))
    alarms = (
        alarms
        if alarms is not None
        else list(session.scalars(select(Alarm).where(Alarm.status == "active")))
    )
    result = []
    for site in session.scalars(select(Site).order_by(Site.id)):
        own = [d for d in devices if d.site_id == site.id]
        ids = {d.id for d in own}
        result.append(
            SiteRead(
                id=site.id,
                name=site.name,
                code=site.code,
                description=site.description,
                devices=len(own),
                devices_down=sum(d.status == "down" for d in own),
                devices_degraded=sum(d.status == "degraded" for d in own),
                active_alarms=sum(a.device_id in ids for a in alarms),
                health_score=average([d.health_score for d in own if d.observed_at]),
                average_latency_ms=average([d.latency_ms for d in own if d.latency_ms is not None]),
                packet_loss_percent=average([d.packet_loss_percent for d in own if d.observed_at]),
            )
        )
    return result


def network_summary(session: Session) -> NetworkSummary:
    # Fixed inventory size makes these bounded reads simpler than premature rollup tables.
    devices = list(session.scalars(select(Device)))
    alarms = list(session.scalars(select(Alarm).where(Alarm.status == "active")))
    status = simulator_status(session)
    return NetworkSummary(
        observed_at=status.last_tick_at,
        simulator=status,
        total_devices=len(devices),
        interfaces=session.scalar(select(func.count()).select_from(Interface)),
        devices_up=sum(d.status == "up" for d in devices),
        devices_down=sum(d.status == "down" for d in devices),
        devices_degraded=sum(d.status == "degraded" for d in devices),
        devices_unknown=sum(d.status == "unknown" for d in devices),
        network_health=average([d.health_score for d in devices if d.observed_at]),
        average_cpu=average([d.cpu_percent for d in devices if d.cpu_percent is not None]),
        average_memory=average([d.memory_percent for d in devices if d.memory_percent is not None]),
        average_latency_ms=average([d.latency_ms for d in devices if d.latency_ms is not None]),
        packet_loss_percent=average([d.packet_loss_percent for d in devices if d.observed_at]),
        bandwidth_mbps=round(sum(d.bandwidth_mbps for d in devices), 2),
        active_alarms=len(alarms),
        alarm_severity_counts={
            severity: sum(a.severity == severity for a in alarms)
            for severity in ("critical", "major", "warning", "info")
        },
        sites=site_summaries(session, devices, alarms),
        recent_events=[
            EventRead.model_validate(e)
            for e in session.scalars(
                select(Event).order_by(Event.occurred_at.desc(), Event.id.desc()).limit(8)
            )
        ],
        recent_incidents=[
            IncidentRead.model_validate(i)
            for i in session.scalars(
                select(Incident).order_by(Incident.started_at.desc(), Incident.id.desc()).limit(5)
            )
        ],
    )
