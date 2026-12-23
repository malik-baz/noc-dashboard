from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.auth.models import User
from app.auth.service import current_user
from app.core.config import Settings
from app.database.session import get_session
from app.main import create_app
from app.network.models import (
    Alarm,
    Device,
    DeviceMetric,
    Event,
    Incident,
    IncidentAffectedDevice,
    Interface,
    SimulatorState,
)
from app.simulation.engine import tick
from app.simulation.source import SyntheticSimulator

pytestmark = pytest.mark.integration
HEADERS = {"X-NOC-Request": "1"}


@pytest.fixture
def demo(network_session):
    session = network_session
    tick(
        session,
        SyntheticSimulator(),
        Settings(simulator_incidents=False),
        datetime.now(UTC) - timedelta(seconds=10),
    )
    session.commit()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[current_user] = lambda: User(
        id=1, username="test-operator", role="admin", password_hash="unused"
    )
    with TestClient(app) as client:
        app.state.redis = SimpleNamespace(publish=Mock(return_value=1))
        yield client, session


def action(client, scenario):
    return client.post("/api/v1/demo/actions", json={"scenario": scenario}, headers=HEADERS)


@pytest.mark.parametrize(
    "kind,scope,down",
    [
        ("wan_outage", 16, 1),
        ("core_switch_failure", 13, 1),
        ("high_cpu", 1, 0),
        ("packet_loss", 16, 0),
        ("ap_failures", 4, 4),
        ("site_outage", 16, 16),
    ],
)
def test_scenario_correlates_observations_and_reset_preserves_history(demo, kind, scope, down):
    client, session = demo
    response = action(client, kind)
    assert response.status_code == 200, response.text
    body = response.json()
    incident_id = body["active_incident"]["id"]
    affected = body["affected_devices"]
    assert len(affected) == scope
    assert sum(d["status"] == "down" for d in affected) == down
    assert sum(d["status"] == "degraded" for d in affected) == scope - down
    assert body["demo_mode"] and not body["simulator"]["automatic_incidents"]
    assert body["active_incident"]["detected_at"]
    assert body["active_incident"]["severity"] == ("critical" if down else "major")
    ids = {d["id"] for d in affected}
    alarms = list(session.scalars(select(Alarm).where(Alarm.status == "active")))
    assert {a.incident_id for a in alarms} == {incident_id}
    assert {a.device_id for a in alarms} == ids
    assert all(
        d.status == "up" for d in session.scalars(select(Device).where(Device.id.not_in(ids)))
    )
    topology = client.get("/api/v1/topology").json()
    assert {n["id"] for n in topology["nodes"] if n["status"] != "up"} == ids
    assert session.scalar(select(func.count()).select_from(DeviceMetric)) == 128
    if down:
        failed = next(d for d in affected if d["status"] == "down")
        assert failed["cpu_percent"] is None and failed["packet_loss_percent"] == 100
        assert failed["bandwidth_mbps"] == 0
        assert all(
            p.oper_state == "down"
            for p in session.scalars(select(Interface).where(Interface.device_id == failed["id"]))
        )
    assert session.scalar(
        select(Event).where(
            Event.event_type == "incident_started", Event.incident_id == incident_id
        )
    ).message.startswith("test-operator")
    client.app.state.redis.publish.assert_called()
    assert action(client, kind).status_code == 409
    # A new process reloads the persisted mode, scope, and incident on subsequent ticks.
    session.expire_all()
    state = session.get(SimulatorState, 1)
    tick(
        session,
        SyntheticSimulator(),
        Settings(simulator_incidents=True),
        state.last_tick_at + timedelta(seconds=5),
    )
    assert not state.automatic_incidents
    assert session.get(Device, affected[0]["id"]).status != "up"
    # Advance the API clock beyond the persisted tick, without sleeping in the test.
    from unittest.mock import patch

    import app.simulation.api as demo_api

    reset_at = state.last_tick_at + timedelta(seconds=1)
    with patch.object(demo_api, "datetime") as clock:
        clock.now.return_value = reset_at
        reset = action(client, "reset")
    assert reset.status_code == 200, reset.text
    assert reset.json()["active_incident"] is None
    assert all(
        d.status == "up" and d.packet_loss_percent < 1 for d in session.scalars(select(Device))
    )
    assert not list(session.scalars(select(Alarm).where(Alarm.status == "active")))
    assert all(a.resolution_source == "recovery" for a in session.scalars(select(Alarm)))
    assert session.get(Incident, incident_id).status == "resolved"
    assert len(list(session.scalars(select(IncidentAffectedDevice)))) == scope
    assert session.scalar(select(func.count()).select_from(DeviceMetric)) >= 192
    assert session.scalar(
        select(Event).where(
            Event.event_type == "incident_recovered", Event.incident_id == incident_id
        )
    )
    tick(
        session,
        SyntheticSimulator(),
        Settings(simulator_incidents=True),
        reset_at + timedelta(minutes=20),
    )
    assert not list(session.scalars(select(Incident).where(Incident.status == "active")))


def test_permissions_validation_and_normal_is_repeatable(demo):
    client, session = demo
    assert client.post("/api/v1/demo/actions", json={"scenario": "wan_outage"}).status_code == 403
    assert (
        client.post(
            "/api/v1/demo/actions",
            json={"scenario": "wan_outage"},
            headers={**HEADERS, "Origin": "https://invalid.example"},
        ).status_code
        == 403
    )
    assert action(client, "arbitrary_command").status_code == 422
    assert (
        client.post(
            "/api/v1/demo/actions", json={"scenario": "reset", "sql": "anything"}, headers=HEADERS
        ).status_code
        == 422
    )
    assert action(client, "normal").status_code == 200
    assert action(client, "normal").status_code == 200
    client.app.dependency_overrides[current_user] = lambda: User(
        id=2, username="viewer", role="readonly", password_hash="unused"
    )
    assert action(client, "reset").status_code == 403
    assert action(client, "wan_outage").status_code == 403
    assert client.get("/api/v1/demo/status").status_code == 200
    del client.app.dependency_overrides[current_user]
    assert action(client, "reset").status_code == 401
    assert client.get("/api/v1/demo/status").status_code == 401


def test_safety_timeout_recovers_without_operator(demo):
    client, session = demo
    result = action(client, "wan_outage").json()
    incident = session.get(Incident, result["active_incident"]["id"])
    end = incident.impairment_ends_at
    for seconds in range(0, 125, 5):
        tick(session, SyntheticSimulator(), Settings(), end + timedelta(seconds=seconds))
    assert incident.status == "resolved"
    assert all(d.status == "up" for d in session.scalars(select(Device)))
    assert session.get(SimulatorState, 1).demo_mode
