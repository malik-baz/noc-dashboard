import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from redis import Redis
from redis.asyncio import Redis as AsyncRedis
from redis.backoff import NoBackoff
from redis.retry import Retry
from sqlalchemy.orm import sessionmaker

from app.api import health, live, system
from app.auth.service import router as auth_router
from app.chatbot.api import router as assistant_router
from app.core.config import get_settings
from app.database.session import build_engine
from app.network.api import router as network_router
from app.network.performance import router as performance_router
from app.reporting.api import router as reporting_router
from app.services.health import VERSION, HealthService
from app.simulation.api import router as demo_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    engine = build_engine(settings)
    cache = Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=settings.redis_password.get_secret_value(),
        socket_connect_timeout=1,
        socket_timeout=1,
        retry=Retry(NoBackoff(), 0),
        decode_responses=True,
    )
    app.state.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    app.state.redis = cache
    app.state.async_redis = AsyncRedis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=settings.redis_password.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=20,
        decode_responses=True,
    )
    app.state.health_service = HealthService(engine, cache, settings)
    try:
        yield
    finally:
        await app.state.async_redis.aclose()
        cache.close()
        engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="NOC Demo API",
        description=(
            "Local, synthetic-only NOC internship project. The minimal AI and RAG demo provides "
            "inventory, metrics, alarms, events, incidents, and simulator state. "
            "Admin operators can acknowledge and close demo alarms. "
            "No devices are contacted."
        ),
        version=VERSION,
        lifespan=lifespan,
    )
    app.include_router(health.router)
    app.include_router(system.router)
    app.include_router(network_router)
    app.include_router(performance_router)
    app.include_router(auth_router)
    app.include_router(live.router)
    app.include_router(demo_router)
    app.include_router(assistant_router)
    app.include_router(reporting_router)

    @app.middleware("http")
    async def response_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        # Do not return exception strings, credentials, or connection URLs to clients.
        logging.getLogger(__name__).error("Unhandled API error (%s)", type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "An internal error occurred"})

    return app


app = create_app()
