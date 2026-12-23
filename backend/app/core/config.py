from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test"] = "development"
    data_source: Literal["synthetic"] = "synthetic"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    postgres_host: str = "postgres"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "noc_demo"
    postgres_user: str = "noc_demo"
    postgres_password: SecretStr
    redis_host: str = "redis"
    redis_port: int = Field(default=6379, ge=1, le=65535)
    redis_password: SecretStr
    demo_admin_username: str = Field(default="demo-admin", pattern=r"^[a-zA-Z0-9_.-]{1,80}$")
    demo_admin_password: SecretStr = SecretStr("Admin-Demo-2026!")
    demo_viewer_username: str = Field(default="demo-viewer", pattern=r"^[a-zA-Z0-9_.-]{1,80}$")
    demo_viewer_password: SecretStr = SecretStr("Viewer-Demo-2026!")
    frontend_origin: str = "http://localhost:3000"
    backend_origin: str = "http://localhost:8000"
    cookie_secure: bool = False
    simulator_seed: int = Field(default=2026, ge=0, le=2147483647)
    simulator_tick_seconds: int = Field(default=5, ge=2, le=30)
    metric_history_seconds: int = Field(default=15, ge=5, le=300)
    metric_retention_hours: int = Field(default=24, ge=1, le=168)
    simulator_incidents: bool = True
    incident_interval_seconds: int = Field(default=300, ge=120, le=86400)
    incident_duration_seconds: int = Field(default=90, ge=90, le=180)
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = Field(default="gpt-5.4-mini", pattern=r"^[a-zA-Z0-9_.-]{1,80}$")
    assistant_max_output_tokens: int = Field(default=700, ge=200, le=2000)

    @property
    def database_url(self) -> URL:
        # URL.create handles reserved characters in user-supplied passwords safely.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
