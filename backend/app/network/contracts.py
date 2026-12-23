from datetime import datetime
from ipaddress import IPv4Address, ip_network
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

DeviceType = Literal["router", "switch", "firewall", "access_point"]
DeviceStatus = Literal["up", "down", "degraded", "unknown"]
Severity = Literal["critical", "major", "warning", "info"]
FaultKind = Literal[
    "high_cpu",
    "high_memory",
    "packet_loss",
    "interface_down",
    "device_unreachable",
    "high_temperature",
    "high_latency",
    "path_degraded",
    "wan_outage",
    "core_switch_failure",
    "ap_failures",
    "site_outage",
]
Percent = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Positive = Annotated[float, Field(ge=0, allow_inf_nan=False)]
RFC1918 = tuple(ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, allow_inf_nan=False)


class DeviceObservation(Contract):
    device_id: int = Field(gt=0)
    recorded_at: datetime
    cpu_percent: Percent | None
    memory_percent: Percent | None
    temperature_c: Annotated[float, Field(ge=-10, le=120)] | None
    latency_ms: Positive | None
    packet_loss_percent: Percent
    bandwidth_mbps: Positive
    health_score: Percent
    uptime_seconds: int = Field(ge=0)
    status: DeviceStatus

    @field_validator("recorded_at")
    @classmethod
    def aware_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("An aware timestamp is required")
        return value


class InterfaceObservation(Contract):
    interface_id: int = Field(gt=0)
    recorded_at: datetime
    utilization_percent: Percent
    bandwidth_mbps: Positive
    errors: int = Field(ge=0)
    oper_state: Literal["up", "down"]

    _aware_time = field_validator("recorded_at")(DeviceObservation.aware_time.__func__)


class DeviceProfile(Contract):
    id: int
    hostname: str
    management_ip: IPv4Address
    device_type: DeviceType
    site_id: int

    @field_validator("management_ip")
    @classmethod
    def private_only(cls, value: IPv4Address) -> IPv4Address:
        if not any(value in network for network in RFC1918):
            raise ValueError("Only private RFC1918 IPv4 management addresses are allowed")
        return value


class InterfaceProfile(Contract):
    id: int
    device_id: int
    admin_state: Literal["up", "down"]
    speed_mbps: int = Field(gt=0)


class ObservationBatch(Contract):
    source: Literal["synthetic"] = "synthetic"
    devices: list[DeviceObservation]
    interfaces: list[InterfaceObservation]


class Fault(Contract):
    kind: FaultKind
    device_id: int
    effects: dict[int, FaultKind] = Field(default_factory=dict)
    immediate: bool = False


class TelemetrySource(Protocol):
    """Storage/HTTP-independent source boundary; no device access is performed."""

    def collect(
        self,
        devices: list[DeviceProfile],
        interfaces: list[InterfaceProfile],
        previous_devices: dict[int, DeviceObservation],
        previous_interfaces: dict[int, InterfaceObservation],
        *,
        seed: int,
        sequence: int,
        at: datetime,
        seconds: int,
        fault: Fault | None,
    ) -> ObservationBatch: ...
