from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth.service import CurrentUser, csrf_guard
from app.chatbot.service import answer_question
from app.core.config import get_settings
from app.database.session import get_session
from app.network.api import no_cache

DB = Annotated[Session, Depends(get_session)]
router = APIRouter(
    prefix="/api/v1/assistant",
    tags=["AI Assistant"],
    dependencies=[Depends(no_cache), Depends(csrf_guard)],
)


class DashboardContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: str = Field(default="/assistant", max_length=120)
    device_id: int | None = Field(default=None, gt=0)
    site_id: int | None = Field(default=None, gt=0)
    visible_metrics: dict[str, float | int | str | None] = Field(default_factory=dict)
    filters: dict[str, str | int | bool] = Field(default_factory=dict)


class AssistantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=2, max_length=500)
    context: DashboardContext = Field(default_factory=DashboardContext)


class ToolUse(BaseModel):
    name: str
    arguments: dict


class SourceUse(BaseModel):
    document_id: int
    title: str
    section: str
    score: float
    content: str


class AssistantResponse(BaseModel):
    session_id: int
    answer: str
    route: Literal["live", "documentation", "mixed"]
    mode: Literal["openai", "local_grounded"]
    tools: list[ToolUse]
    sources: list[SourceUse]


@router.post("/query", response_model=AssistantResponse)
def query_assistant(body: AssistantRequest, session: DB, user: CurrentUser):
    return answer_question(
        session,
        get_settings(),
        user.id,
        user.username,
        body.question.strip(),
        body.context.model_dump(),
    )
