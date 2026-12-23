from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ComponentCheck(BaseModel):
    status: Literal["healthy", "unhealthy"]
    detail: str
    latency_ms: float | None = None


class ReadinessReport(BaseModel):
    status: Literal["ready", "degraded"]
    checked_at: datetime
    version: str
    environment: Literal["development", "test"]
    data_source: Literal["synthetic"]
    phase: int
    checks: dict[str, ComponentCheck]


class LivenessReport(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "noc-api"
    version: str
