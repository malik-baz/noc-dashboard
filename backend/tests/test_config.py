import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_passwords_are_masked_and_reserved_characters_are_not_reparsed():
    settings = Settings(postgres_password="p@ss:/?#%word", redis_password="redis-secret")
    assert settings.database_url.password == "p@ss:/?#%word"
    assert "p@ss" not in repr(settings)
    assert "redis-secret" not in repr(settings)


@pytest.mark.parametrize("source", ["snmp", "cisco", "production", "gnmi"])
def test_only_synthetic_source_can_be_configured(source):
    with pytest.raises(ValidationError):
        Settings(postgres_password="test", redis_password="test", data_source=source)


def test_cannot_silently_run_as_production():
    with pytest.raises(ValidationError):
        Settings(postgres_password="test", redis_password="test", app_env="production")


@pytest.mark.parametrize("port", [0, 65536, -1])
def test_invalid_port_is_rejected(port):
    with pytest.raises(ValidationError):
        Settings(postgres_password="test", redis_password="test", postgres_port=port)
