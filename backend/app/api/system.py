from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.services.health import VERSION

router = APIRouter(prefix="/api/v1", tags=["Platform"])


class SystemInfo(BaseModel):
    name: str = "NOC Demo"
    version: str = VERSION
    phase: int = 7
    data_source: Literal["synthetic"] = "synthetic"
    telemetry_available: bool = True
    authentication_available: bool = True
    ai_available: bool = True


@router.get("/system", response_model=SystemInfo, summary="Get implemented platform capabilities")
def system_info() -> SystemInfo:
    return SystemInfo()
