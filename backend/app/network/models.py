from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Site(Base):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    code: Mapped[str] = mapped_column(String(8), unique=True)
    description: Mapped[str] = mapped_column(String(240))


class DeviceValues:
    cpu_percent: Mapped[float | None] = mapped_column(Float)
    memory_percent: Mapped[float | None] = mapped_column(Float)
    temperature_c: Mapped[float | None] = mapped_column(Float)
    latency_ms: Mapped[float | None] = mapped_column(Float)
    packet_loss_percent: Mapped[float] = mapped_column(Float, default=0)
    bandwidth_mbps: Mapped[float] = mapped_column(Float, default=0)
    health_score: Mapped[float] = mapped_column(Float, default=0)
    uptime_seconds: Mapped[int] = mapped_column(BigInteger, default=0)
    status: Mapped[str] = mapped_column(String(12), default="unknown")


def value_constraints(prefix: str):
    return (
        CheckConstraint("cpu_percent BETWEEN 0 AND 100", name=f"ck_{prefix}_cpu"),
        CheckConstraint("memory_percent BETWEEN 0 AND 100", name=f"ck_{prefix}_memory"),
        CheckConstraint("packet_loss_percent BETWEEN 0 AND 100", name=f"ck_{prefix}_loss"),
        CheckConstraint("health_score BETWEEN 0 AND 100", name=f"ck_{prefix}_health"),
        CheckConstraint(
            "bandwidth_mbps >= 0 AND uptime_seconds >= 0", name=f"ck_{prefix}_positive"
        ),
        CheckConstraint("latency_ms >= 0", name=f"ck_{prefix}_latency"),
        CheckConstraint("status IN ('up','down','degraded','unknown')", name=f"ck_{prefix}_status"),
    )


class Device(DeviceValues, Base):
    __tablename__ = "devices"
    __table_args__ = (
        *value_constraints("device"),
        CheckConstraint(
            "management_ip <<= '10.0.0.0/8'::inet OR "
            "management_ip <<= '172.16.0.0/12'::inet OR "
            "management_ip <<= '192.168.0.0/16'::inet",
            name="ck_device_rfc1918",
        ),
        CheckConstraint(
            "device_type IN ('router','switch','firewall','access_point')", name="ck_device_type"
        ),
        Index("ix_devices_site_status", "site_id", "status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    hostname: Mapped[str] = mapped_column(String(80), unique=True)
    management_ip: Mapped[str] = mapped_column(INET, unique=True)
    device_type: Mapped[str] = mapped_column(String(20))
    vendor: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(40))
    serial_number: Mapped[str] = mapped_column(String(60), unique=True)
    software_version: Mapped[str] = mapped_column(String(40))
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="RESTRICT"))
    role: Mapped[str] = mapped_column(String(60))
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Interface(Base):
    __tablename__ = "interfaces"
    __table_args__ = (
        UniqueConstraint("device_id", "name", name="uq_interface_device_name"),
        CheckConstraint("admin_state IN ('up','down')", name="ck_interface_admin"),
        CheckConstraint("oper_state IN ('up','down','unknown')", name="ck_interface_oper"),
        CheckConstraint("speed_mbps > 0", name="ck_interface_speed"),
        CheckConstraint("utilization_percent BETWEEN 0 AND 100", name="ck_interface_utilization"),
        CheckConstraint("errors >= 0", name="ck_interface_errors"),
        Index("ix_interfaces_device", "device_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(160))
    admin_state: Mapped[str] = mapped_column(String(8), default="up")
    oper_state: Mapped[str] = mapped_column(String(12), default="unknown")
    speed_mbps: Mapped[int] = mapped_column(Integer)
    utilization_percent: Mapped[float] = mapped_column(Float, default=0)
    errors: Mapped[int] = mapped_column(BigInteger, default=0)
    connected_device_id: Mapped[int | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL")
    )
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TopologyLink(Base):
    __tablename__ = "topology_links"
    __table_args__ = (
        UniqueConstraint("source_device_id", "target_device_id", name="uq_topology_link_pair"),
        CheckConstraint("source_device_id < target_device_id", name="ck_topology_link_order"),
        CheckConstraint(
            "link_type IN ('wan','peer','uplink','security','access','wireless')",
            name="ck_topology_link_type",
        ),
        Index("ix_topology_links_source", "source_device_id"),
        Index("ix_topology_links_target", "target_device_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    source_device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    target_device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    link_type: Mapped[str] = mapped_column(String(12))
    description: Mapped[str] = mapped_column(String(120))


class DeviceMetric(DeviceValues, Base):
    __tablename__ = "device_metrics"
    __table_args__ = (
        *value_constraints("metric"),
        Index("ix_device_metrics_time", "recorded_at"),
    )
    device_id: Mapped[int] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), primary_key=True
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)


class InterfaceMetric(Base):
    __tablename__ = "interface_metrics"
    __table_args__ = (
        CheckConstraint("utilization_percent BETWEEN 0 AND 100", name="ck_im_utilization"),
        CheckConstraint("errors >= 0 AND bandwidth_mbps >= 0", name="ck_im_positive"),
        CheckConstraint("oper_state IN ('up','down')", name="ck_im_oper"),
        Index("ix_interface_metrics_time", "recorded_at"),
    )
    interface_id: Mapped[int] = mapped_column(
        ForeignKey("interfaces.id", ondelete="CASCADE"), primary_key=True
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    utilization_percent: Mapped[float] = mapped_column(Float)
    bandwidth_mbps: Mapped[float] = mapped_column(Float)
    errors: Mapped[int] = mapped_column(BigInteger)
    oper_state: Mapped[str] = mapped_column(String(8))


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        Index("ix_incidents_started", "started_at"),
        CheckConstraint(
            "severity IN ('info','warning','major','critical')", name="ck_incident_severity"
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(12), default="active")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Impairment ends first; the incident stays open until metrics/alarms recover.
    impairment_ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    detected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    severity: Mapped[str] = mapped_column(String(12), default="info", server_default="info")
    probable_cause: Mapped[str | None] = mapped_column(String(500))
    impact: Mapped[str | None] = mapped_column(String(500))
    resolution: Mapped[str | None] = mapped_column(String(500))
    follow_up_actions: Mapped[list[str] | None] = mapped_column(JSONB)


class Alarm(Base):
    __tablename__ = "alarms"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('critical','major','warning','info')", name="ck_alarm_severity"
        ),
        CheckConstraint("status IN ('active','resolved')", name="ck_alarm_status"),
        CheckConstraint(
            "resolution_source IN ('recovery','operator') OR resolution_source IS NULL",
            name="ck_alarm_resolution_source",
        ),
        Index(
            "uq_alarm_active_key",
            "dedup_key",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index("ix_alarms_status_severity", "status", "severity"),
        Index("ix_alarms_device_seen", "device_id", "first_seen"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="RESTRICT"))
    interface_id: Mapped[int | None] = mapped_column(
        ForeignKey("interfaces.id", ondelete="RESTRICT")
    )
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"))
    dedup_key: Mapped[str] = mapped_column(String(100))
    severity: Mapped[str] = mapped_column(String(12))
    category: Mapped[str] = mapped_column(String(30))
    alarm_type: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(String(400))
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(12), default="active")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Null means pre-Phase-3 origin unknown; do not guess from historical status.
    resolution_source: Mapped[str | None] = mapped_column(String(12))
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged_by: Mapped[str | None] = mapped_column(String(80))
    site_id: Mapped[int | None] = mapped_column(ForeignKey("sites.id", ondelete="RESTRICT"))
    device_name: Mapped[str | None] = mapped_column(String(80))
    site_name: Mapped[str | None] = mapped_column(String(80))


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_time", "occurred_at"),
        Index("ix_events_device_time", "device_id", "occurred_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id", ondelete="RESTRICT"))
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(12))
    message: Mapped[str] = mapped_column(String(400))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # Nullable for pre-reporting events; never parse message text to invent state history.
    site_id: Mapped[int | None] = mapped_column(ForeignKey("sites.id", ondelete="RESTRICT"))
    device_name: Mapped[str | None] = mapped_column(String(80))
    site_name: Mapped[str | None] = mapped_column(String(80))
    interface_id: Mapped[int | None] = mapped_column(
        ForeignKey("interfaces.id", ondelete="RESTRICT")
    )
    previous_state: Mapped[str | None] = mapped_column(String(12))
    current_state: Mapped[str | None] = mapped_column(String(12))
    admin_state: Mapped[str | None] = mapped_column(String(8))


class SimulatorState(Base):
    __tablename__ = "simulator_state"
    __table_args__ = (CheckConstraint("id = 1", name="ck_simulator_singleton"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    seed: Mapped[int] = mapped_column(Integer)
    sequence: Mapped[int] = mapped_column(BigInteger, default=0)
    last_tick_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_history_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_cleanup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_incident_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    incident_count: Mapped[int] = mapped_column(Integer, default=0)
    tick_seconds: Mapped[int] = mapped_column(Integer, default=5)
    history_seconds: Mapped[int] = mapped_column(Integer, default=15)
    retention_hours: Mapped[int] = mapped_column(Integer, default=24)
    automatic_incidents: Mapped[bool] = mapped_column(Boolean, default=True)
    demo_mode: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class CollectionWindow(Base):
    """Confirmed observation coverage, not an assumption that collection ran continuously."""

    __tablename__ = "collection_windows"
    __table_args__ = (
        CheckConstraint("last_observed_at >= started_at", name="ck_collection_order"),
        Index("ix_collection_windows_time", "started_at", "last_observed_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class HourlyValues:
    """Duration-weighted sufficient statistics; raw samples retain their existing policy."""

    hour_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="RESTRICT"), primary_key=True
    )
    device_name: Mapped[str] = mapped_column(String(80))
    site_name: Mapped[str] = mapped_column(String(80))
    observed_seconds: Mapped[float] = mapped_column(Float, default=0)
    up_seconds: Mapped[float] = mapped_column(Float, default=0)
    down_seconds: Mapped[float] = mapped_column(Float, default=0)
    degraded_seconds: Mapped[float] = mapped_column(Float, default=0)
    unknown_seconds: Mapped[float] = mapped_column(Float, default=0)
    excluded_seconds: Mapped[float] = mapped_column(Float, default=0)
    # Fixed application-owned keys: weighted_sum, seconds, min, max per metric.
    # Null readings contribute no seconds; a real zero contributes normally.
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict)


def hourly_constraints(prefix: str):
    return (
        CheckConstraint(
            "observed_seconds >= 0 AND up_seconds >= 0 AND down_seconds >= 0 AND "
            "degraded_seconds >= 0 AND unknown_seconds >= 0 AND excluded_seconds >= 0",
            name=f"ck_{prefix}_durations",
        ),
        Index(f"ix_{prefix}_time", "hour_start"),
    )


class DeviceHourly(HourlyValues, Base):
    __tablename__ = "device_hourly"
    __table_args__ = hourly_constraints("device_hourly")
    device_id: Mapped[int] = mapped_column(
        ForeignKey("devices.id", ondelete="RESTRICT"), primary_key=True
    )


class InterfaceHourly(HourlyValues, Base):
    __tablename__ = "interface_hourly"
    __table_args__ = hourly_constraints("interface_hourly")
    interface_id: Mapped[int] = mapped_column(
        ForeignKey("interfaces.id", ondelete="RESTRICT"), primary_key=True
    )
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="RESTRICT"))


class IncidentAffectedDevice(Base):
    __tablename__ = "incident_affected_devices"
    incident_id: Mapped[int] = mapped_column(
        ForeignKey("incidents.id", ondelete="RESTRICT"), primary_key=True
    )
    device_id: Mapped[int] = mapped_column(
        ForeignKey("devices.id", ondelete="RESTRICT"), primary_key=True
    )
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="RESTRICT"))
    device_name: Mapped[str] = mapped_column(String(80))
    site_name: Mapped[str] = mapped_column(String(80))
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
