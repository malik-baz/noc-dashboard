import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.session import build_engine
from app.simulation.seed import seed_inventory

pytestmark = pytest.mark.integration


def migration(revision):
    path = next(Path("migrations/versions").glob(revision + "*.py"))
    spec = importlib.util.spec_from_file_location(revision, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_empty_database_migrates_before_inventory_seed_and_is_reversible():
    engine = build_engine(Settings())
    with engine.connect() as connection:
        transaction = connection.begin()
        schema = "topology_migration_test_" + uuid4().hex
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        connection.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
        with Operations.context(MigrationContext.configure(connection)):
            migration("0001").upgrade()
            migration("0002").upgrade()
            migration("0003").upgrade()
            migration("0004").upgrade()
            update = migration("0005")
            update.upgrade()
            assert connection.scalar(text("SELECT count(*) FROM topology_links")) == 0
            demo = migration("0006")
            demo.upgrade()
            with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                assert seed_inventory(session)
                session.commit()
            columns = {c["name"]: c for c in inspect(connection).get_columns("simulator_state")}
            assert columns["demo_mode"]["nullable"] is False
            assert "false" in columns["demo_mode"]["default"]
            assert connection.scalar(text("SELECT count(*) FROM topology_links")) == 94
            assert (
                connection.scalar(text("SELECT count(*) FROM topology_links WHERE link_type='wan'"))
                == 6
            )
            with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                assert not seed_inventory(session)
                assert session.scalar(text("SELECT count(*) FROM topology_links")) == 94
            demo.downgrade()
            assert "demo_mode" not in {
                c["name"] for c in inspect(connection).get_columns("simulator_state")
            }
            update.downgrade()
            assert "topology_links" not in inspect(connection).get_table_names(schema=schema)
        transaction.rollback()
    engine.dispose()
