from dataclasses import dataclass

from app.network.contracts import DeviceObservation, InterfaceObservation, InterfaceProfile


@dataclass(frozen=True)
class Condition:
    key: str
    device_id: int
    alarm_type: str
    severity: str
    category: str
    message: str
    interface_id: int | None = None


# Separate raise/clear thresholds prevent alarm flapping near a boundary.
RULES = (
    ("high_cpu", "cpu_percent", 80, 72, "major", "resource", "%"),
    ("high_memory", "memory_percent", 85, 78, "major", "resource", "%"),
    ("high_temperature", "temperature_c", 75, 68, "warning", "environment", "°C"),
    ("high_latency", "latency_ms", 100, 70, "warning", "performance", "ms"),
    ("packet_loss", "packet_loss_percent", 3, 1, "major", "performance", "%"),
)


def evaluate_conditions(
    sample: DeviceObservation,
    hostname: str,
    device_type: str,
    interfaces: list[InterfaceProfile],
    samples: dict[int, InterfaceObservation],
    previous: dict[str, Condition],
) -> dict[str, Condition]:
    conditions = {}
    prefix = str(sample.device_id)
    if sample.status == "down":
        # Retain unresolved conditions during an outage; missing telemetry is not recovery.
        conditions.update(previous)
        code = "wireless_ap_offline" if device_type == "access_point" else "device_unreachable"
        key = f"{prefix}:{code}"
        conditions[key] = Condition(
            key,
            sample.device_id,
            code,
            "critical",
            "availability",
            f"{hostname}: synthetic reachability failed; 100% probe loss.",
        )
        return conditions

    for code, field, raise_at, clear_at, severity, category, units in RULES:
        key = f"{prefix}:{code}"
        value = getattr(sample, field)
        if value is None:
            if key in previous:
                conditions[key] = previous[key]
            continue
        if value >= raise_at or (key in previous and value > clear_at):
            conditions[key] = Condition(
                key,
                sample.device_id,
                code,
                severity,
                category,
                f"{hostname}: {code.replace('_', ' ')} at {value:.1f}{units} "
                f"(raise ≥{raise_at}{units}, clear ≤{clear_at}{units}).",
            )
    for port in interfaces:
        if port.admin_state == "up" and samples[port.id].oper_state == "down":
            key = f"{prefix}:interface_down:{port.id}"
            conditions[key] = Condition(
                key,
                sample.device_id,
                "interface_down",
                "major",
                "interface",
                f"{hostname}: interface {port.id} is operationally down while administratively up.",
                interface_id=port.id,
            )
    return conditions
