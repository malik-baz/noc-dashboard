"""SSE framing, post-commit hint behavior and session invalidation."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from redis.exceptions import RedisError
from sqlalchemy.orm import sessionmaker

from app.api.live import frame, session_active
from app.auth.service import seed_users
from app.core.config import Settings
from app.database.session import get_session
from app.main import create_app
from app.services.live import CHANNEL, publish_change


@pytest.fixture
def monitored_live(network_session):
    seed_users(network_session, Settings())
    network_session.commit()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: network_session
    with TestClient(app, raise_server_exceptions=False) as client:
        app.state.redis = SimpleNamespace(eval=lambda *args: 1)
        yield client, network_session


def test_live_frames_and_publication_are_bounded():
    assert frame("snapshot", {}) == "event: snapshot\ndata: {}\n\n"
    cache = Mock()
    assert publish_change(cache, "tick")
    cache.publish.assert_called_once_with(CHANNEL, json.dumps({"kind": "tick"}))
    cache.publish.side_effect = RedisError("secret in private connection string")
    assert publish_change(cache, "alarm") is False


@pytest.mark.integration
def test_live_requires_login_and_revocation_closes_session(monitored_live):
    client, session = monitored_live
    assert client.get("/api/v1/live").status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"username": "demo-viewer", "password": "Viewer-Demo-2026!"},
            headers={"X-NOC-Request": "1"},
        ).status_code
        == 200
    )
    token = client.cookies.get("noc_session")
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                session_factory=sessionmaker(
                    bind=session.bind, join_transaction_mode="create_savepoint"
                )
            )
        )
    )
    assert session_active(request, token)
    assert client.post("/api/v1/auth/logout", headers={"X-NOC-Request": "1"}).status_code == 204
    assert not session_active(request, token)
