from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.network.models import (
    Alarm,
    Device,
    Event,
    Incident,
    IncidentAffectedDevice,
    Interface,
    Site,
)
from app.network.queries import require_device, site_summaries


class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DeviceArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: int = Field(gt=0)


class AlarmArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    severity: Literal["critical", "major", "warning", "info"] | None = None


class SiteArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    site_id: int = Field(gt=0)


def device_row(device: Device) -> dict:
    return {
        "id": device.id,
        "hostname": device.hostname,
        "site_id": device.site_id,
        "type": device.device_type,
        "status": device.status,
        "health_score": device.health_score,
        "cpu_percent": device.cpu_percent,
        "memory_percent": device.memory_percent,
        "latency_ms": device.latency_ms,
        "packet_loss_percent": device.packet_loss_percent,
        "last_seen": device.last_seen.isoformat() if device.last_seen else None,
    }


def get_down_devices(session: Session, _: EmptyArgs) -> dict:
    rows = list(session.scalars(select(Device).where(Device.status == "down").order_by(Device.id)))
    return {"count": len(rows), "devices": [device_row(row) for row in rows]}


def get_degraded_devices(session: Session, _: EmptyArgs) -> dict:
    rows = list(
        session.scalars(select(Device).where(Device.status == "degraded").order_by(Device.id))
    )
    return {"count": len(rows), "devices": [device_row(row) for row in rows]}


def get_device_details(session: Session, args: DeviceArgs) -> dict:
    device = require_device(session, args.device_id)
    site = session.get(Site, device.site_id)
    interfaces = list(
        session.scalars(
            select(Interface).where(Interface.device_id == device.id).order_by(Interface.id)
        )
    )
    return {
        **device_row(device),
        "management_ip": str(device.management_ip),
        "vendor": device.vendor,
        "model": device.model,
        "site": site.name,
        "role": device.role,
        "temperature_c": device.temperature_c,
        "bandwidth_mbps": device.bandwidth_mbps,
        "interfaces_down": [
            port.name
            for port in interfaces
            if port.admin_state == "up" and port.oper_state == "down"
        ],
    }


def get_active_alarms(session: Session, args: AlarmArgs) -> dict:
    query = select(Alarm).where(Alarm.status == "active")
    if args.severity:
        query = query.where(Alarm.severity == args.severity)
    rows = list(session.scalars(query.order_by(Alarm.first_seen.desc(), Alarm.id.desc()).limit(50)))
    return {
        "count": len(rows),
        "severity_filter": args.severity,
        "alarms": [
            {
                "id": row.id,
                "severity": row.severity,
                "device": row.device_name,
                "site": row.site_name,
                "type": row.alarm_type,
                "message": row.message,
                "incident_id": row.incident_id,
                "first_seen": row.first_seen.isoformat(),
            }
            for row in rows
        ],
    }


def get_site_health(session: Session, args: SiteArgs) -> dict:
    site = next((row for row in site_summaries(session) if row.id == args.site_id), None)
    if site is None:
        raise ValueError("Site not found")
    return site.model_dump(mode="json")


def get_recent_events(session: Session, _: EmptyArgs) -> dict:
    since = datetime.now(UTC) - timedelta(hours=1)
    rows = list(
        session.scalars(
            select(Event)
            .where(Event.occurred_at >= since)
            .order_by(Event.occurred_at.desc(), Event.id.desc())
            .limit(20)
        )
    )
    return {
        "window": "1h",
        "count": len(rows),
        "events": [
            {
                "type": row.event_type,
                "severity": row.severity,
                "device": row.device_name,
                "site": row.site_name,
                "message": row.message,
                "incident_id": row.incident_id,
                "occurred_at": row.occurred_at.isoformat(),
            }
            for row in rows
        ],
    }


def get_incident_summary(session: Session, _: EmptyArgs) -> dict:
    rows = list(
        session.scalars(
            select(Incident)
            .order_by(
                (Incident.status == "active").desc(), Incident.started_at.desc(), Incident.id.desc()
            )
            .limit(5)
        )
    )
    incidents = []
    for row in rows:
        affected = list(
            session.scalars(
                select(IncidentAffectedDevice)
                .where(IncidentAffectedDevice.incident_id == row.id)
                .order_by(IncidentAffectedDevice.device_id)
            )
        )
        incidents.append(
            {
                "id": row.id,
                "title": row.title,
                "kind": row.kind,
                "status": row.status,
                "severity": row.severity,
                "started_at": row.started_at.isoformat(),
                "probable_cause": row.probable_cause,
                "impact": row.impact,
                "resolution": row.resolution,
                "affected_count": len(affected),
                "affected_devices": [item.device_name for item in affected],
                "affected_sites": sorted({item.site_name for item in affected}),
            }
        )
    return {"active_count": sum(row.status == "active" for row in rows), "incidents": incidents}


TOOLS = {
    "get_down_devices": (EmptyArgs, get_down_devices),
    "get_degraded_devices": (EmptyArgs, get_degraded_devices),
    "get_device_details": (DeviceArgs, get_device_details),
    "get_active_alarms": (AlarmArgs, get_active_alarms),
    "get_site_health": (SiteArgs, get_site_health),
    "get_recent_events": (EmptyArgs, get_recent_events),
    "get_incident_summary": (EmptyArgs, get_incident_summary),
}


def execute_tool(session: Session, name: str, arguments: dict) -> dict:
    if name not in TOOLS:
        raise ValueError("Unknown assistant tool")
    schema, function = TOOLS[name]
    return function(session, schema.model_validate(arguments))
