from unittest.mock import MagicMock

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.services.health import HealthService


@pytest.fixture
def service():
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value.execute.return_value.scalar.return_value = 1
    cache = MagicMock()
    cache.ping.return_value = True
    return HealthService(
        engine, cache, Settings(postgres_password="test", redis_password="test", app_env="test")
    )


def test_healthy_services_pass(service):
    report = service.readiness()
    assert report.status == "ready"
    assert len(report.checks) == 5
    assert report.checked_at.tzinfo is not None
    assert report.checks["postgres"].latency_ms >= 0


def test_database_failure_marks_dependent_features_unavailable(service):
    service.engine.connect.side_effect = OperationalError("hidden query", {}, Exception("password"))
    report = service.readiness()
    assert report.status == "degraded"
    assert report.checks["api"].status == "healthy"
    assert report.checks["redis"].status == "healthy"
    for name in ("postgres", "schema", "pgvector"):
        assert report.checks[name].status == "unhealthy"
    assert "password" not in report.model_dump_json()


def test_redis_failure_does_not_hide_database_state(service):
    service.redis.ping.side_effect = RedisConnectionError("secret endpoint")
    report = service.readiness()
    assert report.status == "degraded"
    assert report.checks["postgres"].status == "healthy"
    assert report.checks["redis"].status == "unhealthy"
    assert "secret" not in report.model_dump_json()


def test_missing_vector_or_schema_fails_readiness(service):
    connection = service.engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.scalar.return_value = None
    report = service.readiness()
    assert report.status == "degraded"
    assert report.checks["pgvector"].status == "unhealthy"
    assert report.checks["schema"].status == "unhealthy"
