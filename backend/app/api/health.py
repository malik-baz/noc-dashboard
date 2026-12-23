from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.schemas.health import LivenessReport, ReadinessReport
from app.services.health import VERSION, HealthService

router = APIRouter(prefix="/health", tags=["Health"])


def get_health_service(request: Request) -> HealthService:
    return request.app.state.health_service


@router.get("/live", response_model=LivenessReport, summary="Check API process liveness")
def live() -> LivenessReport:
    """Liveness is independent of PostgreSQL and Redis availability."""
    return LivenessReport(version=VERSION)


@router.get(
    "/ready",
    response_model=ReadinessReport,
    responses={503: {"model": ReadinessReport, "description": "A dependency is not ready"}},
    summary="Check database, schema, vector extension, and cache readiness",
)
def ready(
    response: Response, health: Annotated[HealthService, Depends(get_health_service)]
) -> ReadinessReport:
    report = health.readiness()
    response.status_code = 200 if report.status == "ready" else 503
    response.headers["Cache-Control"] = "no-store"
    return report
