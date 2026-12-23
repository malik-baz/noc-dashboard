from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.base import Base
from app.database.session import build_engine
from app.main import create_app
from app.simulation.seed import seed_inventory


@pytest.fixture
def client(monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setenv("POSTGRES_PASSWORD", "test-only-password")
    monkeypatch.setenv("REDIS_PASSWORD", "test-only-password")
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    get_settings.cache_clear()


@pytest.fixture
def network_session():
    """Each test owns an isolated, rollback-only PostgreSQL schema, never public data."""
    engine = build_engine(Settings())
    with engine.connect() as connection:
        transaction = connection.begin()
        schema = "test_" + uuid4().hex
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        # pgvector installs the vector type in public; keep the isolated test
        # schema first while allowing PostgreSQL to resolve extension types.
        connection.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
        Base.metadata.create_all(connection)
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            seed_inventory(session)
            yield session
        transaction.rollback()
    engine.dispose()
