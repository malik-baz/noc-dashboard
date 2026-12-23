from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select

from app.ai_tools.tools import execute_tool
from app.auth.models import User
from app.auth.service import current_user, seed_users
from app.chatbot.models import ChatMessage, ChatSession
from app.core.config import Settings, get_settings
from app.database.session import get_session
from app.main import create_app
from app.network.models import Device, SimulatorState
from app.rag.models import Document, DocumentChunk
from app.rag.service import retrieve, seed_runbooks
from app.simulation.engine import tick
from app.simulation.source import SyntheticSimulator

pytestmark = pytest.mark.integration
HEADER = {"X-NOC-Request": "1"}


@pytest.fixture
def assistant_client(network_session):
    settings = Settings(simulator_incidents=False, openai_api_key="")
    seed_users(network_session, settings)
    seed_runbooks(network_session)
    tick(
        network_session,
        SyntheticSimulator(),
        settings,
        datetime.now(UTC) - timedelta(seconds=10),
    )
    network_session.commit()
    user = network_session.scalar(select(User).where(User.username == "demo-admin"))
    app = create_app()
    app.dependency_overrides[get_session] = lambda: network_session
    app.dependency_overrides[current_user] = lambda: user
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as client:
        app.state.redis = SimpleNamespace(publish=lambda *_: 1)
        yield client, network_session
    get_settings.cache_clear()


def ask(client, question, context=None):
    return client.post(
        "/api/v1/assistant/query",
        headers=HEADER,
        json={"question": question, "context": context or {}},
    )


def trigger_wan(client):
    response = client.post("/api/v1/demo/actions", headers=HEADER, json={"scenario": "wan_outage"})
    assert response.status_code == 200, response.text


def test_exact_wan_demo_combines_current_incident_and_runbook(assistant_client):
    client, session = assistant_client
    sessions_before = session.scalar(select(func.count()).select_from(ChatSession))
    messages_before = session.scalar(select(func.count()).select_from(ChatMessage))
    trigger_wan(client)
    response = ask(client, "What happened?")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["route"] == "mixed" and body["mode"] == "local_grounded"
    assert {item["name"] for item in body["tools"]} == {
        "get_incident_summary",
        "get_down_devices",
        "get_degraded_devices",
        "get_active_alarms",
        "get_recent_events",
    }
    assert body["sources"][0]["title"] == "Synthetic WAN Outage Troubleshooting"
    assert "Demo WAN Outage" in body["answer"]
    assert "16 devices" in body["answer"] and "Riyadh HQ" in body["answer"]
    assert "Recommended investigation" in body["answer"]
    assert session.scalar(select(func.count()).select_from(ChatSession)) == sessions_before + 1
    assert session.scalar(select(func.count()).select_from(ChatMessage)) == messages_before + 2

    follow_up = ask(client, "How should I troubleshoot this?").json()
    assert follow_up["route"] == "mixed"
    assert "get_incident_summary" in {item["name"] for item in follow_up["tools"]}
    assert follow_up["sources"][0]["title"] == "Synthetic WAN Outage Troubleshooting"


def test_required_live_and_documentation_questions(assistant_client):
    client, _ = assistant_client
    trigger_wan(client)
    down = ask(client, "What devices are currently down?").json()
    assert down["route"] == "live" and not down["sources"]
    assert [item["name"] for item in down["tools"]] == ["get_down_devices"]
    assert "EDGE-RTR-RUH-01" in down["answer"]

    critical = ask(client, "What are the current critical alarms?").json()
    assert critical["route"] == "live"
    assert critical["tools"] == [
        {"name": "get_active_alarms", "arguments": {"severity": "critical"}}
    ]
    assert "device unreachable" in critical["answer"]

    cpu = ask(client, "How do I troubleshoot high CPU?").json()
    assert cpu["route"] == "documentation" and not cpu["tools"]
    assert cpu["sources"][0]["title"] == "Synthetic High CPU Troubleshooting"
    assert "control-plane" in cpu["answer"]

    jeddah = ask(
        client,
        "What happened to the Jeddah site and what should I investigate?",
    ).json()
    assert jeddah["route"] == "mixed"
    assert {item["name"] for item in jeddah["tools"]} >= {
        "get_incident_summary",
        "get_site_health",
    }
    assert "Jeddah Branch is at" in jeddah["answer"]


def test_tool_allowlist_validates_names_and_arguments(assistant_client):
    _, session = assistant_client
    assert execute_tool(session, "get_down_devices", {})["count"] == 0
    assert execute_tool(session, "get_site_health", {"site_id": 1})["name"] == "Riyadh HQ"
    with pytest.raises(ValueError, match="Unknown assistant tool"):
        execute_tool(session, "execute_sql", {"sql": "select 1"})
    with pytest.raises(ValidationError):
        execute_tool(session, "get_device_details", {"device_id": -1})
    with pytest.raises(ValidationError):
        execute_tool(session, "get_active_alarms", {"severity": "urgent"})
    with pytest.raises(ValidationError):
        execute_tool(session, "get_down_devices", {"sql": "select *"})


def test_runbook_seed_is_idempotent_and_pgvector_retrieval_is_relevant(assistant_client):
    _, session = assistant_client
    assert session.scalar(select(func.count()).select_from(Document)) == 6
    assert session.scalar(select(func.count()).select_from(DocumentChunk)) == 18
    assert seed_runbooks(session) == 0
    result = retrieve(session, "wan outage edge router backup path", 3)
    assert result[0]["title"] == "Synthetic WAN Outage Troubleshooting"
    assert 0 <= result[0]["score"] <= 1
    result = retrieve(session, "high cpu control plane routing churn", 3)
    assert result[0]["title"] == "Synthetic High CPU Troubleshooting"


def test_request_validation_and_context_device_tool(assistant_client):
    client, session = assistant_client
    sequence_before = session.get(SimulatorState, 1).sequence
    assert ask(client, "x").status_code == 422
    assert (
        client.post(
            "/api/v1/assistant/query",
            headers=HEADER,
            json={"question": "What happened?", "context": {}, "sql": "select 1"},
        ).status_code
        == 422
    )
    response = ask(
        client,
        "Why is this device unhealthy?",
        {"page": "/devices/1", "device_id": 1},
    )
    assert response.status_code == 200
    assert "get_device_details" in {item["name"] for item in response.json()["tools"]}
    # Persisted operator state is unaffected by read-only assistant queries.
    assert session.get(SimulatorState, 1).sequence == sequence_before
    assert session.get(Device, 1).status == "up"
