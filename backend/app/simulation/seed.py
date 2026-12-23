import logging
from datetime import UTC, datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import build_engine
from app.network.contracts import DeviceProfile
from app.network.models import Device, Event, Interface, SimulatorState, Site, TopologyLink

SITES = [
    (1, "RUH", "Riyadh HQ", "Fictional headquarters and campus network"),
    (2, "JED", "Jeddah Branch", "Fictional western regional branch"),
    (3, "DMM", "Dammam Branch", "Fictional eastern regional branch"),
    (4, "DC", "Main Data Center", "Fictional primary compute and core network"),
]


def topology_specs():
    """Stable fictional links; IDs follow the documented 16-device site blocks."""
    links: list[tuple[int, int, str, str]] = []
    for site_id, _, site_name, _ in SITES:
        base = (site_id - 1) * 16
        r1, r2, d1, d2, *rest = range(base + 1, base + 17)
        access = rest[:3]
        firewall = rest[3]
        aps = rest[4:]
        links.append((r1, r2, "peer", f"{site_name} edge peer"))
        for router in (r1, r2):
            for distribution in (d1, d2):
                links.append((router, distribution, "uplink", f"{site_name} routed uplink"))
        links.append((d1, d2, "peer", f"{site_name} switching peer"))
        for switch in access:
            for distribution in (d1, d2):
                links.append((distribution, switch, "access", f"{site_name} access uplink"))
        for router in (r1, r2):
            links.append((router, firewall, "security", f"{site_name} security edge"))
        for index, ap in enumerate(aps):
            links.append((access[index % len(access)], ap, "wireless", f"{site_name} AP uplink"))
    dc_base = 48
    for branch_base in (0, 16, 32):
        links.extend(
            (
                (branch_base + 1, dc_base + 1, "wan", "Synthetic primary WAN"),
                (branch_base + 2, dc_base + 2, "wan", "Synthetic secondary WAN"),
            )
        )
    return [(min(a, b), max(a, b), kind, description) for a, b, kind, description in links]


def seed_inventory(session: Session, seed: int = 2026) -> bool:
    """Idempotent, transactional seed; never resets existing metrics or alarm history."""
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(current_schema() || :lock_suffix))"),
        {"lock_suffix": ":noc-seed"},
    )
    if session.get(SimulatorState, 1) is not None:
        counts = (
            session.scalar(select(func.count()).select_from(Site)),
            session.scalar(select(func.count()).select_from(Device)),
            session.scalar(select(func.count()).select_from(Interface)),
        )
        if counts != (4, 64, 232):
            raise ValueError("Seed inventory is incomplete; refusing to overwrite existing data")
        if session.scalar(select(func.count()).select_from(TopologyLink)) != len(topology_specs()):
            raise ValueError("Seed topology is incomplete; refusing to overwrite existing data")
        return False
    if session.scalar(select(func.count()).select_from(Device)):
        raise ValueError("Unrecognized inventory; refusing to replace it")

    for site_id, code, name, description in SITES:
        session.add(Site(id=site_id, code=code, name=name, description=description))
    session.flush()
    profiles: list[tuple[Device, int]] = []
    for site_id, code, _, _ in SITES:
        for slot in range(1, 17):
            device_id = (site_id - 1) * 16 + slot
            if slot <= 2:
                kind, hostname, model, role, ports = (
                    "router",
                    f"EDGE-RTR-{code}-{slot:02}",
                    "C8300-1N1S",
                    "WAN edge",
                    4,
                )
            elif slot <= 7:
                number = slot - 2
                hostname = (
                    f"CORE-SW-{number:02}"
                    if code == "DC" and number <= 2
                    else f"{'DIST' if number <= 2 else 'ACC'}-SW-{code}-{number:02}"
                )
                kind, model, role, ports = "switch", "C9500-48Y4C", "Distribution / access", 6
            elif slot == 8:
                kind, hostname, model, role, ports = (
                    "firewall",
                    f"FW-{code}-01",
                    "FPR-2110",
                    "Security perimeter",
                    4,
                )
            else:
                kind, hostname, model, role, ports = (
                    "access_point",
                    f"AP-{code}-{slot - 8:02}",
                    "C9130AXI",
                    "Wireless access",
                    2,
                )
            ip = f"10.{site_id * 10}.0.{slot + 10}"
            DeviceProfile(
                id=device_id, hostname=hostname, management_ip=ip, device_type=kind, site_id=site_id
            )
            device = Device(
                id=device_id,
                hostname=hostname,
                management_ip=ip,
                device_type=kind,
                vendor="Cisco (synthetic)",
                model=model,
                role=role,
                site_id=site_id,
                serial_number=f"SYN-{code}-{device_id:06}",
                software_version="SIM-IOS-XE 17.12.4",
            )
            session.add(device)
            profiles.append((device, ports))
    session.flush()
    interface_id = 0
    for device, ports in profiles:
        for port in range(1, ports + 1):
            interface_id += 1
            spare = device.device_type == "switch" and port == ports
            connected = (device.site_id - 1) * 16 + 3 if port == 1 else None
            if connected == device.id:
                connected = (device.site_id - 1) * 16 + 1
            session.add(
                Interface(
                    id=interface_id,
                    device_id=device.id,
                    name=f"{'TenGigabitEthernet' if port == 1 else 'GigabitEthernet'}0/{port}",
                    description="Reserved spare"
                    if spare
                    else "Site uplink"
                    if port == 1
                    else "LAN segment",
                    admin_state="down" if spare else "up",
                    oper_state="unknown",
                    speed_mbps=10000
                    if port == 1 and device.device_type != "access_point"
                    else 1000,
                    connected_device_id=connected,
                )
            )
    session.add(SimulatorState(id=1, seed=seed))
    session.add_all(
        TopologyLink(
            source_device_id=source,
            target_device_id=target,
            link_type=kind,
            description=description,
        )
        for source, target, kind, description in topology_specs()
    )
    session.add(
        Event(
            event_type="inventory_seeded",
            severity="info",
            message="Seeded 64 fictional devices across 4 sites; telemetry awaits first tick.",
            occurred_at=datetime.now(UTC),
        )
    )
    session.flush()
    return True


def main() -> None:
    from app.auth.service import seed_users
    from app.rag.service import seed_runbooks

    settings = get_settings()
    engine = build_engine(settings)
    try:
        with Session(engine) as session, session.begin():
            created = seed_inventory(session, settings.simulator_seed)
            seed_users(session, settings)
            chunks = seed_runbooks(session)
        logging.warning(
            "Synthetic inventory %s; %s runbook chunks created",
            "created" if created else "already present",
            chunks,
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
