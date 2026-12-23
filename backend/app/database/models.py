from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.models import LoginSession, User  # noqa: F401
from app.chatbot.models import ChatMessage, ChatSession  # noqa: F401
from app.database.base import Base
from app.network.models import (  # noqa: F401
    Alarm,
    CollectionWindow,
    Device,
    DeviceHourly,
    DeviceMetric,
    Event,
    Incident,
    IncidentAffectedDevice,
    Interface,
    InterfaceHourly,
    InterfaceMetric,
    SimulatorState,
    Site,
    TopologyLink,
)
from app.rag.models import Document, DocumentChunk  # noqa: F401


class PlatformState(Base):
    """One bootstrap row, not simulated network inventory."""

    __tablename__ = "platform_state"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_platform_singleton"),
        CheckConstraint("data_source = 'synthetic'", name="ck_platform_synthetic"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    data_source: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
