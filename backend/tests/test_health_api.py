from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from app.api.health import get_health_service
from app.schemas.health import ComponentCheck, ReadinessReport


def make_report(failed: str | None = None) -> ReadinessReport:
    return ReadinessReport(
        status="degraded" if failed else "ready",
        checked_at=datetime.now(UTC),
        version="0.7.0",
        environment="test",
        data_source="synthetic",
        phase=7,
        checks={
            name: ComponentCheck(
                status="unhealthy" if failed == name else "healthy", detail="Test check"
            )
            for name in ("api", "postgres", "pgvector", "redis", "schema")
        },
    )


def test_liveness_does_not_query_dependencies(client):
    broken = Mock(side_effect=AssertionError("Liveness must not use dependencies"))
    client.app.dependency_overrides[get_health_service] = broken
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    broken.assert_not_called()


def test_ready_response_is_validated_and_not_cached(client):
    health = Mock()
    health.readiness.return_value = make_report()
    client.app.dependency_overrides[get_health_service] = lambda: health
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert ReadinessReport.model_validate(response.json()).status == "ready"


@pytest.mark.parametrize("component", ["postgres", "redis", "pgvector", "schema"])
def test_failed_dependency_returns_503(client, component):
    health = Mock()
    health.readiness.return_value = make_report(component)
    client.app.dependency_overrides[get_health_service] = lambda: health
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"][component]["status"] == "unhealthy"


def test_unexpected_errors_are_sanitized(client):
    health = Mock()
    health.readiness.side_effect = RuntimeError("postgresql://user:secret@private-db")
    client.app.dependency_overrides[get_health_service] = lambda: health
    response = client.get("/health/ready")
    assert response.status_code == 500
    assert response.json() == {"detail": "An internal error occurred"}
    assert "secret" not in response.text


def test_platform_capabilities_are_honest(client):
    response = client.get("/api/v1/system")
    assert response.status_code == 200
    assert response.json()["data_source"] == "synthetic"
    assert response.json()["phase"] == 7
    assert response.json()["telemetry_available"] is True
    assert response.json()["authentication_available"] is True
    assert response.json()["ai_available"] is True


def test_openapi_documents_readiness_failure(client):
    spec = client.get("/openapi.json").json()
    assert "503" in spec["paths"]["/health/ready"]["get"]["responses"]
    assert "/api/v1/system" in spec["paths"]
    assert client.get("/docs").status_code == 200


def test_unknown_routes_and_unimplemented_mutations_are_not_exposed(client):
    assert client.get("/api/v1/not-implemented").status_code == 404
    assert client.post("/api/v1/system", json={"data_source": "snmp"}).status_code == 405
    assert client.post("/api/v1/scenarios/reset").status_code == 404


def test_response_security_headers(client):
    response = client.get("/health/live")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
