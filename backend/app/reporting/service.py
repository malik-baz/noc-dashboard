from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.network.models import Alarm, Device, DeviceHourly, Incident, IncidentAffectedDevice
from app.network.queries import site_summaries


def _weighted_average(rows: list[DeviceHourly], key: str) -> float | None:
    weighted_sum = 0.0
    seconds = 0.0
    for row in rows:
        value = (row.metrics or {}).get(key) or {}
        weighted_sum += float(value.get("weighted_sum") or 0)
        seconds += float(value.get("seconds") or 0)
    return round(weighted_sum / seconds, 2) if seconds else None


def _executive_summary(kpis: dict, incidents: list[Incident], major: list[dict]) -> str:
    availability = kpis["availability_percent"]
    first = (
        f"Observed network availability during the last 24 hours was {availability:.2f}%."
        if availability is not None
        else "Network availability is unavailable because no covered historical interval exists."
    )
    impaired = kpis["degraded_devices"] + kpis["down_devices"]
    current = (
        f" At the report cutoff, {impaired} of {kpis['total_devices']} devices require attention."
        if impaired
        else f" All {kpis['total_devices']} devices are currently healthy."
    )
    history = (
        f" {len(incidents)} incident{'s' if len(incidents) != 1 else ''} overlapped the period, "
        f"including {kpis['critical_incidents']} critical incident"
        f"{'s' if kpis['critical_incidents'] != 1 else ''}."
        if incidents
        else " No incidents overlapped the reporting period."
    )
    latest = ""
    if major:
        item = major[0]
        scope = ", ".join(item["sites"]) or "an unavailable site scope"
        latest = (
            f" The latest major incident, {item['name']}, affected "
            f"{item['affected_device_count']} devices at {scope} and is {item['status']}."
        )
    return first + current + history + latest


def management_report(session: Session, at: datetime | None = None) -> dict:
    cutoff = at or datetime.now(UTC)
    period_start = cutoff - timedelta(hours=24)
    floor = period_start.replace(minute=0, second=0, microsecond=0)
    evidence_start = floor if floor == period_start else floor + timedelta(hours=1)

    devices = list(session.scalars(select(Device).order_by(Device.id)))
    rows = list(
        session.scalars(
            select(DeviceHourly).where(
                DeviceHourly.hour_start >= evidence_start,
                DeviceHourly.hour_start <= cutoff,
            )
        )
    )
    known_seconds = sum(row.up_seconds + row.degraded_seconds + row.down_seconds for row in rows)
    reachable_seconds = sum(row.up_seconds + row.degraded_seconds for row in rows)
    availability = round(100 * reachable_seconds / known_seconds, 2) if known_seconds else None

    incidents = list(
        session.scalars(
            select(Incident)
            .where(
                Incident.started_at <= cutoff,
                or_(Incident.ended_at.is_(None), Incident.ended_at >= period_start),
            )
            .order_by(Incident.started_at.desc(), Incident.id.desc())
        )
    )
    incident_ids = [incident.id for incident in incidents]
    affected = (
        list(
            session.scalars(
                select(IncidentAffectedDevice).where(
                    IncidentAffectedDevice.incident_id.in_(incident_ids)
                )
            )
        )
        if incident_ids
        else []
    )
    scope: dict[int, list[IncidentAffectedDevice]] = defaultdict(list)
    for item in affected:
        scope[item.incident_id].append(item)

    major = []
    for incident in incidents:
        if incident.severity not in ("major", "critical"):
            continue
        incident_scope = scope[incident.id]
        end = incident.ended_at or cutoff
        major.append(
            {
                "id": incident.id,
                "name": incident.title,
                "severity": incident.severity,
                "status": incident.status,
                "sites": sorted({item.site_name for item in incident_scope}),
                "affected_device_count": len({item.device_id for item in incident_scope}),
                "started_at": incident.started_at,
                "resolved_at": incident.ended_at,
                "duration_minutes": round(
                    max(0, (end - incident.started_at).total_seconds()) / 60, 1
                ),
            }
        )

    resolved = [
        incident
        for incident in incidents
        if incident.ended_at
        and incident.detected_at
        and period_start <= incident.ended_at <= cutoff
    ]
    mttr = (
        round(
            sum((incident.ended_at - incident.detected_at).total_seconds() for incident in resolved)
            / len(resolved)
            / 60,
            1,
        )
        if resolved
        else None
    )
    active_alarms = list(session.scalars(select(Alarm).where(Alarm.status == "active")))
    kpis = {
        "availability_percent": availability,
        "total_devices": len(devices),
        "healthy_devices": sum(device.status == "up" for device in devices),
        "degraded_devices": sum(device.status == "degraded" for device in devices),
        "down_devices": sum(device.status == "down" for device in devices),
        "total_incidents": len(incidents),
        "critical_incidents": sum(incident.severity == "critical" for incident in incidents),
        "active_alarms": len(active_alarms),
        "mttr_minutes": mttr,
        "average_latency_ms": _weighted_average(rows, "latency_ms"),
        "average_packet_loss_percent": _weighted_average(rows, "packet_loss_percent"),
    }

    significant_by_site: dict[int, set[int]] = defaultdict(set)
    for incident in incidents:
        if incident.severity in ("major", "critical"):
            for item in scope[incident.id]:
                significant_by_site[item.site_id].add(incident.id)
    attention = []
    for site in site_summaries(session, devices, active_alarms):
        significant = len(significant_by_site[site.id])
        if site.devices_down or site.devices_degraded or significant:
            attention.append(
                {
                    "id": site.id,
                    "name": site.name,
                    "health_score": site.health_score,
                    "devices_down": site.devices_down,
                    "devices_degraded": site.devices_degraded,
                    "active_alarms": site.active_alarms,
                    "significant_incidents": significant,
                }
            )

    recommendations = []
    if kpis["down_devices"] or kpis["degraded_devices"]:
        recommendations.append(
            f"Prioritize recovery of {kpis['down_devices']} down and "
            f"{kpis['degraded_devices']} degraded devices."
        )
    critical_alarms = sum(alarm.severity == "critical" for alarm in active_alarms)
    if critical_alarms:
        recommendations.append(
            f"Review and assign the {critical_alarms} unresolved critical alarms."
        )
    wan_sites = sorted(
        {
            item.site_name
            for incident in incidents
            if incident.kind == "wan_outage"
            for item in scope[incident.id]
        }
    )
    if wan_sites:
        recommendations.append(
            f"Review WAN resilience and recovery evidence for {', '.join(wan_sites)}."
        )
    if any(incident.kind == "high_cpu" for incident in incidents):
        recommendations.append(
            "Review devices associated with high-CPU incidents and routing churn."
        )
    if (
        kpis["average_packet_loss_percent"] is not None
        and kpis["average_packet_loss_percent"] >= 3
    ):
        recommendations.append("Investigate the elevated observed packet loss during this period.")
    if kpis["critical_incidents"]:
        recommendations.append(
            "Confirm corrective actions and closure evidence for critical incidents."
        )
    if not recommendations:
        recommendations = [
            "Continue routine monitoring; no current impairment requires management action.",
            "Retain the verified 24-hour incident and alarm record for the next "
            "operational review.",
            "Maintain normal escalation coverage for the monitored synthetic sites.",
        ]

    unavailable = []
    if availability is None:
        unavailable.append("Overall Network Availability")
    if mttr is None:
        unavailable.append("MTTR")
    if kpis["average_latency_ms"] is None:
        unavailable.append("Average Latency")
    if kpis["average_packet_loss_percent"] is None:
        unavailable.append("Average Packet Loss")
    return {
        "title": "Management Report — Last 24 Hours",
        "period_label": "Last 24 Hours",
        "period_start": period_start,
        "cutoff": cutoff,
        "evidence_start": evidence_start,
        "executive_summary": _executive_summary(kpis, incidents, major),
        "kpis": kpis,
        "major_incidents": major[:10],
        "sites_requiring_attention": attention,
        "recommendations": recommendations[:5],
        "unavailable_kpis": unavailable,
        "methodology_note": (
            "Availability and performance use retained duration-weighted device history from "
            "the first complete hour boundary within the requested window through the cutoff. "
            "Current device and alarm counts are point-in-time values. The incident table "
            "shows the ten most recent major or critical incidents."
        ),
    }
