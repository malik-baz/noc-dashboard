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


def migration(revision):
    path = next(Path("migrations/versions").glob(revision + "*.py"))
    spec = importlib.util.spec_from_file_location(revision, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade_preserves_legacy_facts_without_inventing_missing_history():
    engine = build_engine(Settings())
    with engine.connect() as connection:
        transaction = connection.begin()
        schema = "migration_test_" + uuid4().hex
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
        with Operations.context(MigrationContext.configure(connection)):
            migration("0001").upgrade()
            migration("0002").upgrade()
            connection.execute(
                text("""
                INSERT INTO sites (id, name, code, description)
                VALUES (1, 'Legacy Lab', 'LAB', 'Synthetic');
                INSERT INTO devices (id, hostname, management_ip, device_type, vendor, model,
                    serial_number, software_version, site_id, role, packet_loss_percent,
                    bandwidth_mbps, health_score, uptime_seconds, status)
                VALUES (1, 'LEGACY-SW', '10.1.0.1', 'switch', 'Synthetic', 'Demo', 'SYN1',
                    'SIM1', 1, 'Core', 0, 0, 100, 10, 'up');
                INSERT INTO incidents (id, device_id, kind, title, status, started_at, ended_at,
                    impairment_ends_at)
                VALUES (1, 1, 'high_cpu', 'Historical fault', 'resolved',
                    '2026-09-01 10:00Z', '2026-09-01 10:05Z', '2026-09-01 10:04Z');
                INSERT INTO alarms (id, device_id, incident_id, dedup_key, severity, category,
                    alarm_type, message, first_seen, last_updated, status,
                    resolved_at, acknowledged)
                VALUES (1, 1, 1, '1:high_cpu', 'major', 'resource', 'high_cpu', 'Original evidence',
                    '2026-09-01 10:01Z', '2026-09-01 10:05Z', 'resolved',
                    '2026-09-01 10:05Z', false);
                INSERT INTO events (id, device_id, incident_id, event_type, severity, message)
                VALUES (1, 1, 1, 'alarm_raised', 'major', 'Original event');
            """)
            )
            update = migration("0003")
            update.upgrade()
            incident = (
                connection.execute(text("SELECT * FROM incidents WHERE id=1")).mappings().one()
            )
            assert incident["severity"] == "major" and incident["detected_at"].minute == 1
            assert incident["started_at"].minute == 0 and incident["ended_at"].minute == 5
            assert incident["probable_cause"] is None and incident["resolution"] is None
            assert (
                connection.scalar(text("SELECT message FROM alarms WHERE id=1"))
                == "Original evidence"
            )
            assert connection.scalar(text("SELECT current_state FROM events WHERE id=1")) is None
            for table in (
                "device_hourly",
                "interface_hourly",
                "collection_windows",
                "incident_affected_devices",
            ):
                assert connection.scalar(text(f"SELECT count(*) FROM {table}")) == 0
            update.downgrade()
            assert "device_hourly" not in inspect(connection).get_table_names(schema=schema)
            assert connection.scalar(text("SELECT count(*) FROM alarms")) == 1
            update.upgrade()
            assert connection.scalar(text("SELECT severity FROM incidents")) == "major"
        transaction.rollback()
    engine.dispose()
