from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.service import current_user
from app.database.session import get_session
from app.network.api import no_cache
from app.reporting.schemas import ManagementReport
from app.reporting.service import management_report

router = APIRouter(
    prefix="/api/v1/reports",
    tags=["Management report"],
    dependencies=[Depends(no_cache), Depends(current_user)],
)
DB = Annotated[Session, Depends(get_session)]


@router.get("/management-24h", response_model=ManagementReport)
def management_24h(session: DB):
    return management_report(session)
