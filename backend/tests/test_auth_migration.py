"""New auth tables migrate cleanly without touching synthetic history."""

import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from app.core.config import Settings
from app.database.session import build_engine

pytestmark = pytest.mark.integration


def test_auth_migration_is_reversible():
    path = next(Path("migrations/versions").glob("0004*.py"))
    spec = importlib.util.spec_from_file_location("auth_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = build_engine(Settings())
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            schema = "auth_migration_test_" + uuid4().hex
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            # Exercise 0004 against an existing alarm row; no history may be rewritten.
            connection.execute(text("CREATE TABLE alarms (id integer PRIMARY KEY)"))
            connection.execute(text("INSERT INTO alarms (id) VALUES (1)"))
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
                names = inspect(connection).get_table_names(schema=schema)
                assert "users" in names and "user_sessions" in names
                assert (
                    connection.scalar(text("SELECT resolution_source FROM alarms WHERE id=1"))
                    is None
                )
                connection.execute(
                    text(
                        "INSERT INTO users (username, password_hash, role) "
                        "VALUES ('synthetic-user', '$argon2id$synthetic', 'readonly')"
                    )
                )
                assert connection.scalar(text("SELECT count(*) FROM users")) == 1
                migration.downgrade()
                assert "users" not in inspect(connection).get_table_names(schema=schema)
                assert connection.scalar(text("SELECT count(*) FROM alarms")) == 1
            transaction.rollback()
    finally:
        engine.dispose()
