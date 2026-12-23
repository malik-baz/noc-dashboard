from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ReportModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ManagementKpis(ReportModel):
    availability_percent: float | None
    total_devices: int
    healthy_devices: int
    degraded_devices: int
    down_devices: int
    total_incidents: int
    critical_incidents: int
    active_alarms: int
    mttr_minutes: float | None
    average_latency_ms: float | None
    average_packet_loss_percent: float | None


class MajorIncident(ReportModel):
    id: int
    name: str
    severity: str
    status: str
    sites: list[str]
    affected_device_count: int
    started_at: datetime
    resolved_at: datetime | None
    duration_minutes: float


class AttentionSite(ReportModel):
    id: int
    name: str
    health_score: float | None
    devices_down: int
    devices_degraded: int
    active_alarms: int
    significant_incidents: int


class ManagementReport(ReportModel):
    title: str
    period_label: str
    period_start: datetime
    cutoff: datetime
    evidence_start: datetime
    executive_summary: str
    kpis: ManagementKpis
    major_incidents: list[MajorIncident]
    sites_requiring_attention: list[AttentionSite]
    recommendations: list[str]
    unavailable_kpis: list[str]
    methodology_note: str
