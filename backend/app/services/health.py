import logging
from datetime import UTC, datetime
from time import perf_counter

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.schemas.health import ComponentCheck, ReadinessReport

logger = logging.getLogger(__name__)
VERSION = "0.7.0"
SCHEMA_REVISION = "0007_assistant_rag"


def elapsed_ms(start: float) -> float:
    return round((perf_counter() - start) * 1000, 2)


class HealthService:
    def __init__(self, engine: Engine, redis: Redis, settings: Settings):
        self.engine = engine
        self.redis = redis
        self.settings = settings

    def readiness(self) -> ReadinessReport:
        checks = {"api": ComponentCheck(status="healthy", detail="API accepting requests")}
        start = perf_counter()
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            checks["postgres"] = ComponentCheck(
                status="healthy", detail="Database reachable", latency_ms=elapsed_ms(start)
            )
        except SQLAlchemyError:
            logger.warning("Database readiness probe failed")
            checks["postgres"] = ComponentCheck(status="unhealthy", detail="Database unavailable")

        if checks["postgres"].status == "healthy":
            checks["pgvector"] = self._database_check(
                "SELECT extversion FROM pg_extension WHERE extname = 'vector'",
                "Vector extension enabled",
                "Vector extension missing or unavailable",
            )
            checks["schema"] = self._database_check(
                "SELECT 1 FROM alembic_version, platform_state "
                "WHERE version_num = :revision AND platform_state.id = 1 "
                "AND platform_state.data_source = 'synthetic'",
                "Migrations applied; synthetic environment initialized",
                "Migration or bootstrap state unavailable",
                {"revision": SCHEMA_REVISION},
            )
        else:
            checks["pgvector"] = ComponentCheck(
                status="unhealthy", detail="Cannot verify while database is unavailable"
            )
            checks["schema"] = ComponentCheck(
                status="unhealthy", detail="Cannot verify while database is unavailable"
            )

        start = perf_counter()
        try:
            if not self.redis.ping():
                raise RedisError("Ping returned false")
            checks["redis"] = ComponentCheck(
                status="healthy", detail="Cache reachable", latency_ms=elapsed_ms(start)
            )
        except (RedisError, OSError):
            logger.warning("Redis readiness probe failed")
            checks["redis"] = ComponentCheck(status="unhealthy", detail="Cache unavailable")

        return ReadinessReport(
            status="ready" if all(c.status == "healthy" for c in checks.values()) else "degraded",
            checked_at=datetime.now(UTC),
            version=VERSION,
            environment=self.settings.app_env,
            data_source=self.settings.data_source,
            phase=7,
            checks=checks,
        )

    def _database_check(
        self, query: str, success: str, failure: str, params: dict | None = None
    ) -> ComponentCheck:
        # Only fixed application-owned queries reach this private helper.
        start = perf_counter()
        try:
            with self.engine.connect() as connection:
                value = connection.execute(text(query), params or {}).scalar()
            if value is not None:
                return ComponentCheck(
                    status="healthy", detail=success, latency_ms=elapsed_ms(start)
                )
        except SQLAlchemyError:
            logger.warning("Database feature readiness probe failed")
        return ComponentCheck(status="unhealthy", detail=failure, latency_ms=elapsed_ms(start))
