from datetime import datetime
from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.network.contracts import DeviceObservation, DeviceStatus, DeviceType, Severity


class ReadModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DeviceRead(ReadModel):
    id: int
    hostname: str
    management_ip: IPv4Address
    device_type: DeviceType
    vendor: str
    model: str
    serial_number: str
    software_version: str
    site_id: int
    role: str
    status: DeviceStatus
    health_score: float
    cpu_percent: float | None
    memory_percent: float | None
    temperature_c: float | None
    latency_ms: float | None
    packet_loss_percent: float
    bandwidth_mbps: float
    uptime_seconds: int
    observed_at: datetime | None
    last_seen: datetime | None


class InterfaceRead(ReadModel):
    id: int
    device_id: int
    name: str
    description: str
    admin_state: str
    oper_state: str
    speed_mbps: int
    utilization_percent: float
    errors: int
    connected_device_id: int | None
    observed_at: datetime | None


class SiteRead(ReadModel):
    id: int
    name: str
    code: str
    description: str
    devices: int = 0
    devices_down: int = 0
    devices_degraded: int = 0
    active_alarms: int = 0
    health_score: float | None = None
    average_latency_ms: float | None = None
    packet_loss_percent: float | None = None


class TopologyNode(ReadModel):
    id: int
    hostname: str
    device_type: DeviceType
    site_id: int
    status: DeviceStatus
    health_score: float


class TopologyLinkRead(ReadModel):
    id: int
    source_device_id: int
    target_device_id: int
    link_type: Literal["wan", "peer", "uplink", "security", "access", "wireless"]
    description: str


class TopologyRead(BaseModel):
    observed_at: datetime | None
    sites: list[SiteRead]
    nodes: list[TopologyNode]
    links: list[TopologyLinkRead]


class AlarmRead(ReadModel):
    id: int
    device_id: int
    interface_id: int | None
    incident_id: int | None
    severity: Severity
    category: str
    alarm_type: str
    message: str
    first_seen: datetime
    last_updated: datetime
    status: Literal["active", "resolved"]
    resolved_at: datetime | None
    resolution_source: Literal["recovery", "operator"] | None
    acknowledged: bool
    acknowledged_by: str | None
    site_id: int | None
    device_name: str | None
    site_name: str | None


class EventRead(ReadModel):
    id: int
    device_id: int | None
    incident_id: int | None
    event_type: str
    severity: str
    message: str
    occurred_at: datetime
    site_id: int | None
    device_name: str | None
    site_name: str | None
    interface_id: int | None
    previous_state: str | None
    current_state: str | None
    admin_state: str | None


class IncidentRead(ReadModel):
    id: int
    device_id: int
    kind: str
    title: str
    status: str
    started_at: datetime
    impairment_ends_at: datetime
    ended_at: datetime | None
    detected_at: datetime | None
    severity: Severity
    probable_cause: str | None
    impact: str | None
    resolution: str | None
    follow_up_actions: list[str] | None


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class MetricHistory(BaseModel):
    device_id: int
    since: datetime
    until: datetime
    items: list[DeviceObservation]
    limit: int
    truncated: bool
    order: Literal["oldest_first"] = "oldest_first"


class InterfaceHistoryItem(ReadModel):
    interface_id: int
    recorded_at: datetime
    utilization_percent: float
    bandwidth_mbps: float
    errors: int
    oper_state: str


class SimulatorRead(BaseModel):
    status: Literal["waiting", "running", "stale"]
    source: Literal["synthetic"] = "synthetic"
    sequence: int
    seed: int
    last_tick_at: datetime | None
    age_seconds: float | None
    tick_seconds: int
    history_seconds: int
    retention_hours: int
    automatic_incidents: bool


class NetworkSummary(BaseModel):
    observed_at: datetime | None
    simulator: SimulatorRead
    total_devices: int
    interfaces: int
    devices_up: int
    devices_down: int
    devices_degraded: int
    devices_unknown: int
    network_health: float | None
    average_cpu: float | None
    average_memory: float | None
    average_latency_ms: float | None
    packet_loss_percent: float | None
    bandwidth_mbps: float
    active_alarms: int
    alarm_severity_counts: dict[str, int] = Field(default_factory=dict)
    sites: list[SiteRead]
    recent_events: list[EventRead]
    recent_incidents: list[IncidentRead]
