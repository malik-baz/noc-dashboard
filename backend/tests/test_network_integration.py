from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.auth.models import User
from app.auth.service import current_user
from app.core.config import Settings, get_settings
from app.database.session import get_session
from app.main import create_app
from app.network.contracts import Fault
from app.network.models import (
    Alarm,
    Device,
    DeviceMetric,
    Event,
    Incident,
    Interface,
    InterfaceMetric,
    SimulatorState,
    Site,
    TopologyLink,
)
from app.network.queries import simulator_status
from app.simulation.engine import tick
from app.simulation.seed import seed_inventory
from app.simulation.source import SyntheticSimulator

pytestmark = pytest.mark.integration
AT = datetime.now(UTC) - timedelta(minutes=10)


@pytest.fixture
def network_client(network_session):
    get_settings.cache_clear()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: network_session
    app.dependency_overrides[current_user] = lambda: User(
        id=1, username="test-reader", role="readonly", password_hash="unused"
    )
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    get_settings.cache_clear()


def step(session, at=AT, source=None, **config):
    settings = Settings(simulator_incidents=False, **config)
    return tick(session, source or SyntheticSimulator(), settings, at)


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


class ForcedFault(SyntheticSimulator):
    def __init__(self, kind, device_id=1):
        self.fault = Fault(kind=kind, device_id=device_id)

    def collect(self, *args, **kwargs):
        return super().collect(*args, **{**kwargs, "fault": self.fault})


def test_seed_inventory_is_complete_idempotent_and_preserves_history(network_session):
    session = network_session
    assert [count(session, model) for model in (Site, Device, Interface, TopologyLink)] == [
        4,
        64,
        232,
        94,
    ]
    assert session.scalar(select(Device).where(Device.hostname == "CORE-SW-01"))
    assert step(session)
    sequence = session.get(SimulatorState, 1).sequence
    assert not seed_inventory(session, seed=999)
    assert session.get(SimulatorState, 1).seed == 2026
    assert session.get(SimulatorState, 1).sequence == sequence
    assert count(session, DeviceMetric) == 64
    assert count(session, InterfaceMetric) == 232
    assert all(d.status == "up" and d.last_seen == AT for d in session.scalars(select(Device)))


def test_topology_api_returns_stored_links_and_live_health(network_client, network_session):
    assert step(network_session)
    response = network_client.get("/api/v1/topology")
    assert response.status_code == 200
    topology = response.json()
    assert len(topology["sites"]) == 4
    assert len(topology["nodes"]) == 64
    assert len(topology["links"]) == 94
    assert all(node["status"] == "up" for node in topology["nodes"])
    assert {link["link_type"] for link in topology["links"]} == {
        "wan",
        "peer",
        "uplink",
        "security",
        "access",
        "wireless",
    }
    site = network_client.get("/api/v1/topology?site_id=1").json()
    assert len(site["sites"]) == 1 and len(site["nodes"]) == 16
    assert len(site["links"]) == 22
    assert all(node["site_id"] == 1 for node in site["nodes"])
    assert network_client.get("/api/v1/topology?site_id=999").status_code == 404


def test_database_also_rejects_nonprivate_management_address(network_session):
    with pytest.raises(IntegrityError), network_session.begin_nested():
        network_session.get(Device, 1).management_ip = "203.0.113.10"
        network_session.flush()


def test_tick_due_guard_restart_and_history_cadence(network_session):
    session = network_session
    assert step(session)
    first_cpu = session.get(Device, 1).cpu_percent
    assert not step(session)
    assert not step(session, AT - timedelta(seconds=1))
    session.commit()  # Savepoint commit simulates a new process reading the checkpoint.
    session.expire_all()
    assert step(session, AT + timedelta(seconds=5))
    assert session.get(Device, 1).cpu_percent != first_cpu
    assert count(session, DeviceMetric) == 64
    assert step(session, AT + timedelta(seconds=15))
    assert count(session, DeviceMetric) == 128
    assert session.get(SimulatorState, 1).sequence == 3


def test_alarm_deduplication_recovery_and_recurrence(network_session):
    session = network_session
    step(session)
    source = ForcedFault("interface_down")
    for seconds in (5, 10):
        step(session, AT + timedelta(seconds=seconds), source)
    assert count(session, Alarm) == 1
    alarm = session.scalar(select(Alarm))
    assert alarm.status == "active" and alarm.first_seen == AT + timedelta(seconds=5)
    assert alarm.last_updated == AT + timedelta(seconds=10)
    assert session.get(Device, 1).status == "degraded"
    step(session, AT + timedelta(seconds=15))
    step(session, AT + timedelta(seconds=20))
    assert alarm.status == "resolved"
    assert session.get(Device, 1).status == "up"
    assert (
        session.scalar(
            select(func.count()).select_from(Event).where(Event.event_type == "alarm_recovered")
        )
        == 1
    )
    step(session, AT + timedelta(seconds=25), source)
    assert count(session, Alarm) == 2


def test_unreachable_ap_preserves_last_seen_and_recovers(network_session):
    session = network_session
    step(session)
    step(session, AT + timedelta(seconds=15), ForcedFault("device_unreachable", 9))
    device = session.get(Device, 9)
    assert device.status == "down" and device.last_seen == AT
    assert device.cpu_percent is None and device.packet_loss_percent == 100
    assert session.scalar(select(Alarm)).alarm_type == "wireless_ap_offline"
    sample = session.get(DeviceMetric, (9, AT + timedelta(seconds=15)))
    assert sample.status == "down" and sample.health_score == 0
    step(session, AT + timedelta(seconds=20))
    assert device.status == "up" and device.last_seen == AT + timedelta(seconds=20)
    assert device.packet_loss_percent < 1


def test_invalid_source_batch_rolls_back_tick_and_never_partially_updates(network_session):
    class BrokenSource(SyntheticSimulator):
        def collect(self, *args, **kwargs):
            batch = super().collect(*args, **kwargs)
            batch.interfaces[-1].bandwidth_mbps = 999999
            return batch

    session = network_session
    step(session)
    old_cpu = session.get(Device, 1).cpu_percent
    with pytest.raises(ValueError, match="capacity"), session.begin_nested():
        step(session, AT + timedelta(seconds=15), BrokenSource())
    assert session.get(Device, 1).cpu_percent == old_cpu
    assert session.get(SimulatorState, 1).sequence == 1
    assert count(session, DeviceMetric) == 64


def test_automatic_incident_is_correlated_and_resolves_after_alarm_recovery(network_session):
    session = network_session
    step(session)
    state = session.get(SimulatorState, 1)
    state.incident_count = 2  # Third reproducible event is interface-down on device 3.
    state.next_incident_at = AT + timedelta(seconds=5)
    settings = Settings(simulator_incidents=True)
    source = SyntheticSimulator()
    assert tick(session, source, settings, AT + timedelta(seconds=5))
    incident = session.scalar(select(Incident))
    alarm = session.scalar(select(Alarm))
    assert incident.status == "active" and alarm.incident_id == incident.id
    assert tick(session, source, settings, AT + timedelta(seconds=95))
    assert incident.status == "resolved" and alarm.status == "resolved"
    assert incident.ended_at == AT + timedelta(seconds=95)
    assert state.next_incident_at == incident.ended_at + timedelta(seconds=300)
    assert count(session, Incident) == 1


def test_retention_deletes_old_metrics_but_preserves_audit_events(network_session):
    session = network_session
    step(session, AT - timedelta(hours=2), metric_retention_hours=1)
    original_event_ids = set(session.scalars(select(Event.id)))
    step(session, AT, metric_retention_hours=1)
    assert count(session, DeviceMetric) == 64
    assert count(session, InterfaceMetric) == 232
    assert session.scalar(select(func.min(DeviceMetric.recorded_at))) == AT
    # Resuming after a two-hour gap adds coverage/baseline events, but deletes none.
    assert original_event_ids <= set(session.scalars(select(Event.id)))


def test_simulator_freshness_is_separate_from_device_reachability(network_session):
    assert simulator_status(network_session, AT).status == "waiting"
    step(network_session)
    assert simulator_status(network_session, AT + timedelta(seconds=5)).status == "running"
    assert simulator_status(network_session, AT + timedelta(seconds=31)).status == "stale"
    assert network_session.get(Device, 1).status == "up"


def test_device_filters_sorting_pagination_and_literal_search(network_client, network_session):
    step(network_session)
    client = network_client
    response = client.get("/api/v1/devices?site_id=1&device_type=router&status=up&order=desc")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["total"] == 2
    assert [d["hostname"] for d in response.json()["items"]] == [
        "EDGE-RTR-RUH-02",
        "EDGE-RTR-RUH-01",
    ]
    assert client.get("/api/v1/devices?limit=1&offset=1").json()["total"] == 64
    assert client.get("/api/v1/devices?search=CORE-SW-01").json()["total"] == 1
    assert client.get("/api/v1/devices?search=10.10.0.11").json()["total"] == 1
    for search in ("%", "_", "' OR 1=1 --"):
        assert client.get("/api/v1/devices", params={"search": search}).json()["total"] == 0
    assert client.get("/api/v1/devices/1").json()["status"] == "up"
    assert len(client.get("/api/v1/devices/1/interfaces").json()) == 4


@pytest.mark.parametrize(
    "path",
    [
        "devices?limit=201",
        "devices?offset=-1",
        "devices?site_id=-1",
        "devices?status=broken",
        "devices?sort_by=DROP TABLE",
        "alarms?severity=invalid",
        "events?minutes=0",
        "devices/1/metrics?time_range=forever",
        "devices/1/metrics?limit=1001",
    ],
)
def test_api_rejects_invalid_query_arguments(network_client, path):
    assert network_client.get("/api/v1/" + path).status_code == 422


def test_api_histories_alarms_sites_and_summaries(network_client, network_session):
    session, client = network_session, network_client
    step(session)
    step(session, AT + timedelta(seconds=15), ForcedFault("device_unreachable", 9))
    alarms = client.get("/api/v1/alarms?severity=critical&site_id=1&device_id=9").json()
    assert alarms["total"] == 1 and not alarms["items"][0]["acknowledged"]
    assert client.get("/api/v1/alarms?site_id=2").json()["total"] == 0
    assert client.get("/api/v1/devices?severity=critical").json()["items"][0]["id"] == 9
    assert client.get("/api/v1/events?device_id=9").json()["total"] >= 2
    history = client.get("/api/v1/devices/9/metrics?time_range=1h&limit=1").json()
    assert history["truncated"] and history["items"][0]["status"] == "down"
    history = client.get("/api/v1/devices/9/metrics").json()
    assert [d["status"] for d in history["items"]] == ["up", "down"]
    assert client.get("/api/v1/interfaces/1/metrics").json()["total"] == 2
    summary = client.get("/api/v1/network/summary").json()
    assert (summary["devices_up"], summary["devices_down"], summary["active_alarms"]) == (63, 1, 1)
    assert client.get("/api/v1/sites").json()[0]["devices_down"] == 1
    assert client.get("/api/v1/incidents").json()["total"] == 0


def test_absent_resources_and_write_routes(network_client):
    for path in (
        "devices/999",
        "devices/999/metrics",
        "devices/999/interfaces",
        "interfaces/999/metrics",
        "alarms?device_id=999",
    ):
        assert network_client.get("/api/v1/" + path).status_code == 404
    for path in ("devices", "alarms", "simulator/status", "incidents"):
        assert network_client.post("/api/v1/" + path, json={}).status_code == 405
    assert network_client.post("/api/v1/scenarios/reset").status_code == 404
