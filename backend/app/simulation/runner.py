import json
import logging
import signal
import threading
from datetime import UTC, datetime
from pathlib import Path

from redis import Redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import build_engine
from app.services.live import publish_change
from app.simulation.engine import tick
from app.simulation.source import SyntheticSimulator

HEARTBEAT = Path("/tmp/noc-simulator-health.json")


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    logger = logging.getLogger("noc.simulator")
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    engine = build_engine(settings)
    cache = Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=settings.redis_password.get_secret_value(),
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    source = SyntheticSimulator()
    logger.info("Starting synthetic-only source with %ss ticks", settings.simulator_tick_seconds)
    failures = 0
    try:
        while not stop.is_set():
            try:
                with Session(engine) as session, session.begin():
                    advanced = tick(session, source, settings, datetime.now(UTC))
                if advanced:
                    # The DB transaction has committed. Pub/Sub is a hint, never the record.
                    publish_change(cache, "tick")
                    tmp = HEARTBEAT.with_suffix(".tmp")
                    tmp.write_text(
                        json.dumps(
                            {
                                "at": datetime.now(UTC).isoformat(),
                                "interval": settings.simulator_tick_seconds,
                            }
                        )
                    )
                    tmp.replace(HEARTBEAT)
                failures = 0
            except Exception as exc:
                failures += 1
                # Credentials/connection strings must not appear in logs.
                logger.error("Tick rolled back (%s); retrying", type(exc).__name__)
            stop.wait(min(30, settings.simulator_tick_seconds * max(1, failures)))
    finally:
        cache.close()
        engine.dispose()
        logger.info("Simulator stopped")


if __name__ == "__main__":
    main()
