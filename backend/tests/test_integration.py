import subprocess

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.models import PlatformState
from app.database.session import build_engine

pytestmark = pytest.mark.integration


def test_live_api_checks_real_dependencies():
    response = httpx.get("http://backend:8000/health/ready", timeout=10)
    assert response.status_code == 200
    assert all(check["status"] == "healthy" for check in response.json()["checks"].values())


def test_postgres_has_bootstrap_state_and_working_vector_operator():
    engine = build_engine(Settings())
    try:
        with Session(engine) as session:
            platform = session.scalar(select(PlatformState).where(PlatformState.id == 1))
            assert platform is not None
            assert platform.data_source == "synthetic"
            assert platform.created_at.tzinfo is not None
            distance = session.execute(
                text("SELECT '[1,2,3]'::vector <-> '[1,2,4]'::vector")
            ).scalar()
            assert distance == 1.0
    finally:
        engine.dispose()


def test_migrations_are_repeatable_and_model_matches_database():
    subprocess.run(["alembic", "upgrade", "head"], check=True, capture_output=True, text=True)
    subprocess.run(["alembic", "check"], check=True, capture_output=True, text=True)
