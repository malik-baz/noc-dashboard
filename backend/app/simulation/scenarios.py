"""Small, fixed scenario catalog. All effects apply to synthetic observations only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.network.contracts import Fault
from app.network.models import Device, Incident, IncidentAffectedDevice, TopologyLink

SCENARIOS = {
    "wan_outage": (
        "WAN Outage",
        "EDGE-RTR-RUH-01",
        "Primary Riyadh WAN router fails. The site remains reachable over a congested backup path.",
    ),
    "core_switch_failure": (
        "Core Switch Failure",
        "CORE-SW-01",
        "One data-center core switch fails. Its switching and wireless dependencies "
        "lose redundancy and experience congestion.",
    ),
    "high_cpu": (
        "High CPU",
        "CORE-SW-01",
        "A synthetic control-plane workload raises core CPU and probe latency.",
    ),
    "packet_loss": (
        "Packet Loss",
        "EDGE-RTR-JED-01",
        "A lossy Jeddah WAN path raises latency, packet loss and interface errors across the site.",
    ),
    "ap_failures": (
        "Multiple AP Failures",
        "AP-RUH-01",
        "Four Riyadh wireless access points lose power; the wired network remains available.",
    ),
    "site_outage": (
        "Site Outage",
        "EDGE-RTR-DMM-01",
        "A simulated Dammam power outage makes every device at that site unavailable.",
    ),
}


def scenario_scope(session: Session, kind: str) -> tuple[Device, list[Device]]:
    root = session.scalar(select(Device).where(Device.hostname == SCENARIOS[kind][1]))
    if root is None:
        raise ValueError("Scenario root device is missing")
    devices = list(session.scalars(select(Device).order_by(Device.id)))
    ids = {root.id}
    if kind in ("wan_outage", "packet_loss", "site_outage"):
        ids = {d.id for d in devices if d.site_id == root.site_id}
    elif kind == "ap_failures":
        ids = {
            d.id for d in devices if d.site_id == root.site_id and d.device_type == "access_point"
        }
        ids = set(sorted(ids)[:4])
    elif kind == "core_switch_failure":
        # Follow only switching/access dependencies, not WAN/security edges. A
        # redundant peer degrades rather than becoming unavailable with its partner.
        links = list(
            session.scalars(
                select(TopologyLink).where(
                    TopologyLink.link_type.in_(("peer", "access", "wireless"))
                )
            )
        )
        while True:
            expanded = ids | {
                endpoint
                for link in links
                if link.source_device_id in ids or link.target_device_id in ids
                for endpoint in (link.source_device_id, link.target_device_id)
            }
            if expanded == ids:
                break
            ids = expanded
    return root, [d for d in devices if d.id in ids]


def incident_fault(session: Session, incident: Incident, *, immediate: bool) -> Fault:
    ids = list(
        session.scalars(
            select(IncidentAffectedDevice.device_id).where(
                IncidentAffectedDevice.incident_id == incident.id
            )
        )
    )
    effects = {}
    for device_id in ids:
        if incident.kind in ("wan_outage", "core_switch_failure"):
            effects[device_id] = (
                "device_unreachable" if device_id == incident.device_id else "path_degraded"
            )
        elif incident.kind in ("site_outage", "ap_failures"):
            effects[device_id] = "device_unreachable"
        elif incident.kind == "packet_loss":
            effects[device_id] = (
                "packet_loss" if device_id == incident.device_id else "path_degraded"
            )
        else:
            effects[device_id] = incident.kind
    return Fault(
        kind=incident.kind, device_id=incident.device_id, effects=effects, immediate=immediate
    )
