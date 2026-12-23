"""Write reporting evidence at ingestion time; no report/UI/AI generation lives here."""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.network.models import (
    CollectionWindow,
    Device,
    DeviceHourly,
    Event,
    Interface,
    InterfaceHourly,
    Site,
)

DEVICE_METRICS = (
    "cpu_percent",
    "memory_percent",
    "temperature_c",
    "latency_ms",
    "packet_loss_percent",
    "bandwidth_mbps",
    "health_score",
)


def hour_segments(start: datetime, end: datetime):
    while start < end:
        hour = start.replace(minute=0, second=0, microsecond=0)
        boundary = min(end, hour + timedelta(hours=1))
        yield hour, (boundary - start).total_seconds()
        start = boundary


def add_values(row, seconds: float, status: str, values: dict[str, float | None]):
    row.observed_seconds = (row.observed_seconds or 0) + seconds
    column = f"{status}_seconds"
    setattr(row, column, (getattr(row, column) or 0) + seconds)
    stats = {key: dict(value) for key, value in (row.metrics or {}).items()}
    for name, value in values.items():
        if value is None:
            continue
        stat = stats.setdefault(name, {"weighted_sum": 0, "seconds": 0, "min": value, "max": value})
        stat["weighted_sum"] += value * seconds
        stat["seconds"] += seconds
        stat["min"] = min(stat["min"], value)
        stat["max"] = max(stat["max"], value)
    row.metrics = stats


def retain_previous_interval(
    session: Session,
    devices: list[Device],
    interfaces: list[Interface],
    at: datetime,
    tick_seconds: int,
) -> tuple[bool, dict[int, Site]]:
    """Left-hold interpolation only across contiguous observations; never bridge outages.

    Called after batch validation, before current snapshots are overwritten. Coverage begins
    with the first post-upgrade tick. The latest observation is an endpoint, not future time.
    """
    sites = {s.id: s for s in session.scalars(select(Site))}
    window = session.scalar(select(CollectionWindow).order_by(CollectionWindow.id.desc()).limit(1))
    previous_at = window.last_observed_at if window else None
    contiguous = bool(
        previous_at
        and 0 < (at - previous_at).total_seconds() <= max(30, tick_seconds * 3)
        and all(d.observed_at == previous_at for d in devices)
        and all(i.observed_at == previous_at for i in interfaces)
    )
    if not contiguous:
        session.add(CollectionWindow(started_at=at, last_observed_at=at))
        session.add(
            Event(
                event_type="collection_resumed" if window else "collection_started",
                severity="info",
                occurred_at=at,
                message="Reporting coverage starts here; preceding unobserved time is unknown.",
            )
        )
        return True, sites

    device_map = {d.id: d for d in devices}
    for hour, seconds in hour_segments(previous_at, at):
        existing_devices = {
            (r.device_id, r.site_id): r
            for r in session.scalars(select(DeviceHourly).where(DeviceHourly.hour_start == hour))
        }
        existing_ports = {
            (r.interface_id, r.site_id): r
            for r in session.scalars(
                select(InterfaceHourly).where(InterfaceHourly.hour_start == hour)
            )
        }
        for device in devices:
            row = existing_devices.get((device.id, device.site_id))
            if row is None:
                row = DeviceHourly(
                    device_id=device.id,
                    site_id=device.site_id,
                    hour_start=hour,
                    device_name=device.hostname,
                    site_name=sites[device.site_id].name,
                )
                session.add(row)
            add_values(
                row,
                seconds,
                device.status,
                {name: getattr(device, name) for name in DEVICE_METRICS},
            )
        for port in interfaces:
            device = device_map[port.device_id]
            row = existing_ports.get((port.id, device.site_id))
            if row is None:
                row = InterfaceHourly(
                    interface_id=port.id,
                    device_id=device.id,
                    site_id=device.site_id,
                    hour_start=hour,
                    device_name=device.hostname,
                    site_name=sites[device.site_id].name,
                )
                session.add(row)
            add_values(
                row,
                seconds,
                "excluded" if port.admin_state == "down" else port.oper_state,
                {
                    "utilization_percent": port.utilization_percent,
                    "bandwidth_mbps": port.speed_mbps * port.utilization_percent / 100,
                },
            )
    window.last_observed_at = at
    return False, sites


def record_state(
    session: Session,
    device: Device,
    site: Site,
    at: datetime,
    previous: str | None,
    current: str,
    *,
    port: Interface | None = None,
    incident_id: int | None = None,
):
    session.add(
        Event(
            device_id=device.id,
            site_id=site.id,
            device_name=device.hostname,
            site_name=site.name,
            interface_id=port.id if port else None,
            previous_state=previous,
            current_state=current,
            admin_state=port.admin_state if port else None,
            incident_id=incident_id,
            event_type="interface_state_changed" if port else "device_state_changed",
            severity="critical" if not port and current == "down" else "info",
            occurred_at=at,
            message=f"{device.hostname}{' / ' + port.name if port else ''}: "
            f"{previous or 'baseline'} → {current}.",
        )
    )
