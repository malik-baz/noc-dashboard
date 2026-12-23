"""Phase 3 authorization, audit and chart behavior against isolated synthetic data."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select

from app.auth.models import LoginSession, User
from app.auth.service import seed_users
from app.core.config import Settings
from app.database.session import get_session
from app.main import create_app
from app.network.models import Alarm, Device, Event
from app.simulation.engine import tick
from app.simulation.source import SyntheticSimulator

pytestmark = pytest.mark.integration
HEADER = {"X-NOC-Request": "1"}


@pytest.fixture
def monitored(network_session):
    seed_users(network_session, Settings())
    network_session.commit()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: network_session
    with TestClient(app, raise_server_exceptions=False) as client:
        # Rate limiting is exercised separately from session and role behavior.
        app.state.redis = SimpleNamespace(eval=lambda *args: 1, publish=lambda *args: 1)
        yield client, network_session


def sign_in(client, username, password):
    return client.post(
        "/api/v1/auth/login", json={"username": username, "password": password}, headers=HEADER
    )


def test_accounts_are_hashed_seed_idempotent_and_session_revocable(monitored):
    client, session = monitored
    rows = session.scalars(select(User).order_by(User.id)).all()
    assert len(rows) == 2
    assert all(u.password_hash.startswith("$argon2id$") for u in rows)
    assert all("Demo-2026" not in u.password_hash for u in rows)
    seed_users(session, Settings())
    assert session.scalar(select(func.count()).select_from(User)) == 2
    assert client.get("/api/v1/devices").status_code == 401
    assert sign_in(client, "demo-viewer", "wrong").status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login", json={"username": "demo-viewer", "password": "Viewer-Demo-2026!"}
        ).status_code
        == 403
    )
    response = sign_in(client, "demo-viewer", "Viewer-Demo-2026!")
    assert response.status_code == 200 and response.json()["role"] == "readonly"
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=strict" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["username"] == "demo-viewer"
    assert client.get("/api/v1/devices?limit=1").status_code == 200
    assert client.post("/api/v1/auth/logout", headers=HEADER).status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    assert session.scalar(select(func.count()).select_from(LoginSession)) == 0


def test_admin_alarm_permissions_and_operator_audit(monitored):
    client, session = monitored
    notification = Mock(return_value=1)
    client.app.state.redis.publish = notification
    now = datetime.now(UTC)
    device = session.get(Device, 1)
    session.add(
        Alarm(
            device_id=1,
            dedup_key="phase3:test-alarm",
            severity="major",
            category="resource",
            alarm_type="high_cpu",
            message="Synthetic CPU pressure",
            first_seen=now,
            last_updated=now,
            status="active",
            acknowledged=False,
            site_id=device.site_id,
            device_name=device.hostname,
            site_name="Riyadh HQ",
        )
    )
    session.commit()
    alarm = session.scalar(select(Alarm).where(Alarm.dedup_key == "phase3:test-alarm"))
    path = f"/api/v1/alarms/{alarm.id}"
    assert client.post(path + "/acknowledge", headers=HEADER).status_code == 401
    sign_in(client, "demo-viewer", "Viewer-Demo-2026!")
    assert client.post(path + "/acknowledge", headers=HEADER).status_code == 403
    assert client.post(path + "/resolve", headers=HEADER).status_code == 403
    sign_in(client, "demo-admin", "Admin-Demo-2026!")
    assert client.post(path + "/acknowledge").status_code == 403
    assert (
        client.post(
            path + "/acknowledge", headers={**HEADER, "Origin": "https://untrusted.example"}
        ).status_code
        == 403
    )
    ack = client.post(path + "/acknowledge", headers=HEADER)
    assert ack.status_code == 200 and ack.json()["acknowledged_by"] == "demo-admin"
    assert client.get("/api/v1/alarms?acknowledged=true").json()["total"] == 1
    closed = client.post(path + "/resolve", headers=HEADER)
    assert closed.status_code == 200 and closed.json()["status"] == "resolved"
    assert closed.json()["resolved_at"] is not None
    assert closed.json()["resolution_source"] == "operator"
    assert session.get(Device, 1).status == "unknown"  # Alarm action cannot fake device recovery.
    types = set(session.scalars(select(Event.event_type).where(Event.device_id == 1)))
    assert {"alarm_acknowledged", "alarm_operator_closed"} <= types
    assert notification.call_count == 2
    assert all(call.args[0] == "noc:changes:v1" for call in notification.call_args_list)


def test_session_expiry_and_monitoring_validation(monitored):
    client, session = monitored
    sign_in(client, "demo-viewer", "Viewer-Demo-2026!")
    assert client.get("/api/v1/performance?site_id=999").status_code == 404
    assert client.get("/api/v1/performance?time_range=bogus").status_code == 422
    assert client.get("/api/v1/incidents?device_id=999").status_code == 404
    login = session.scalar(select(LoginSession))
    login.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()
    assert client.get("/api/v1/network/summary").status_code == 401


def test_password_rotation_revokes_sessions_and_redis_limits_login(monitored):
    client, session = monitored
    assert sign_in(client, "demo-viewer", "Viewer-Demo-2026!").status_code == 200
    assert session.scalar(select(func.count()).select_from(LoginSession)) == 1
    seed_users(session, Settings(demo_viewer_password=SecretStr("Rotated-Viewer-2026!")))
    session.commit()
    assert client.get("/api/v1/auth/me").status_code == 401
    assert sign_in(client, "demo-viewer", "Rotated-Viewer-2026!").status_code == 200
    client.app.state.redis = SimpleNamespace(eval=lambda *args: 11)
    assert sign_in(client, "demo-viewer", "Rotated-Viewer-2026!").status_code == 429


def test_performance_uses_real_samples_and_preserves_empty_buckets(monitored):
    client, session = monitored
    sign_in(client, "demo-viewer", "Viewer-Demo-2026!")
    empty = client.get("/api/v1/performance?device_id=1&time_range=1h").json()
    assert empty["populated_buckets"] == 0
    assert all(point["cpu_percent"] is None for point in empty["items"])
    at = datetime.now(UTC) - timedelta(minutes=1)
    tick(session, SyntheticSimulator(), Settings(simulator_incidents=False), at)
    session.commit()
    observed = client.get("/api/v1/performance?device_id=1&time_range=1h").json()
    assert observed["scope_devices"] == 1 and observed["populated_buckets"] >= 1
    assert 0 < observed["populated_buckets"] < len(observed["items"])
    assert any(point["cpu_percent"] is not None for point in observed["items"])
