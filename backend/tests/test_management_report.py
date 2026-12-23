from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.models import User
from app.auth.service import current_user
from app.core.config import Settings
from app.database.session import get_session
from app.main import create_app
from app.network.models import DeviceHourly
from app.reporting.service import management_report
from app.simulation.engine import tick
from app.simulation.source import SyntheticSimulator

pytestmark = pytest.mark.integration
HEADERS = {"X-NOC-Request": "1"}


@pytest.fixture
def report_client(network_session):
    tick(
        network_session,
        SyntheticSimulator(),
        Settings(simulator_incidents=False),
        datetime.now(UTC) - timedelta(seconds=10),
    )
    network_session.commit()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: network_session
    app.dependency_overrides[current_user] = lambda: User(
        id=1, username="report-operator", role="admin", password_hash="unused"
    )
    with TestClient(app) as client:
        app.state.redis = SimpleNamespace(publish=lambda *_: 1)
        yield client, network_session


def action(client, scenario):
    return client.post("/api/v1/demo/actions", headers=HEADERS, json={"scenario": scenario})


def test_management_report_tracks_wan_outage_and_retains_recovery(report_client):
    client, _ = report_client
    assert action(client, "normal").status_code == 200
    normal = client.get("/api/v1/reports/management-24h")
    assert normal.status_code == 200
    baseline = normal.json()
    assert baseline["kpis"]["total_devices"] == 64
    assert baseline["kpis"]["healthy_devices"] == 64
    assert baseline["kpis"]["down_devices"] == 0

    triggered = action(client, "wan_outage")
    assert triggered.status_code == 200, triggered.text
    outage = client.get("/api/v1/reports/management-24h").json()
    assert outage["kpis"]["down_devices"] == 1
    assert outage["kpis"]["degraded_devices"] == 15
    assert outage["kpis"]["total_incidents"] == baseline["kpis"]["total_incidents"] + 1
    assert outage["kpis"]["critical_incidents"] >= 1
    assert outage["major_incidents"][0]["name"].startswith("Demo WAN Outage")
    assert outage["major_incidents"][0]["affected_device_count"] == 16
    assert outage["major_incidents"][0]["sites"] == ["Riyadh HQ"]
    assert any(site["name"] == "Riyadh HQ" for site in outage["sites_requiring_attention"])
    assert any("WAN resilience" in item for item in outage["recommendations"])

    assert action(client, "normal").status_code == 200
    recovered = client.get("/api/v1/reports/management-24h").json()
    assert recovered["kpis"]["healthy_devices"] == 64
    assert recovered["kpis"]["total_incidents"] == outage["kpis"]["total_incidents"]
    incident = next(item for item in recovered["major_incidents"] if "WAN Outage" in item["name"])
    assert incident["status"] == "resolved" and incident["resolved_at"]


def test_availability_and_performance_match_retained_history(report_client):
    _, session = report_client
    cutoff = datetime.now(UTC)
    report = management_report(session, cutoff)
    rows = list(
        session.scalars(
            select(DeviceHourly).where(
                DeviceHourly.hour_start >= report["evidence_start"],
                DeviceHourly.hour_start <= cutoff,
            )
        )
    )
    known = sum(row.up_seconds + row.degraded_seconds + row.down_seconds for row in rows)
    reachable = sum(row.up_seconds + row.degraded_seconds for row in rows)
    expected = round(100 * reachable / known, 2) if known else None
    assert report["kpis"]["availability_percent"] == expected
    if not rows:
        assert "Overall Network Availability" in report["unavailable_kpis"]


def test_report_requires_authentication(report_client):
    client, _ = report_client
    del client.app.dependency_overrides[current_user]
    assert client.get("/api/v1/reports/management-24h").status_code == 401
