import math
import random
from datetime import datetime

from app.network.contracts import (
    DeviceObservation,
    DeviceProfile,
    Fault,
    InterfaceObservation,
    InterfaceProfile,
    ObservationBatch,
)


def approach(previous: float | None, target: float, step: float, seconds: int = 5) -> float:
    if previous is None:
        return round(target, 2)
    step *= seconds / 5
    smoothing = 1 - 0.7 ** (seconds / 5)
    return round(previous + max(-step, min(step, (target - previous) * smoothing)), 2)


class SyntheticSimulator:
    """Pure deterministic source. No sockets, device clients, or database access."""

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
        fault: Fault | None = None,
    ) -> ObservationBatch:
        device_samples = []
        interface_samples = []
        for profile in devices:
            rng = random.Random(f"{seed}:{sequence}:{profile.id}")
            previous = previous_devices.get(profile.id)
            kind = (
                fault.effects.get(profile.id, fault.kind if fault.device_id == profile.id else None)
                if fault
                else None
            )
            down = kind == "device_unreachable"
            phase = sequence * seconds / 120 + profile.id
            baseline = {
                "cpu_percent": 28 + profile.id % 24 + math.sin(phase) * 5,
                "memory_percent": 38 + profile.id % 25 + math.sin(phase / 3) * 1.5,
                "temperature_c": 37 + profile.id % 10 + math.sin(phase / 2),
                "latency_ms": 4
                + profile.site_id * 2
                + (12 if profile.device_type == "router" else 0),
                "packet_loss_percent": 0.12 + abs(math.sin(phase)) * 0.18,
            }
            targets = dict(baseline)
            fault_targets = {
                "high_cpu": ("cpu_percent", 96),
                "high_memory": ("memory_percent", 94),
                "high_temperature": ("temperature_c", 86),
                "high_latency": ("latency_ms", 180),
                "packet_loss": ("packet_loss_percent", 12),
            }
            if kind in fault_targets:
                field, value = fault_targets[kind]
                targets[field] = value
            if kind in ("packet_loss", "path_degraded", "high_cpu"):
                targets["latency_ms"] = 140
            if kind == "path_degraded":
                targets["packet_loss_percent"] = 6
            steps = {
                "cpu_percent": 3,
                "memory_percent": 1.2,
                "temperature_c": 1.6,
                "latency_ms": 15,
                "packet_loss_percent": 1.4,
            }
            if kind == "high_cpu":
                steps["cpu_percent"] = 4
            if kind == "high_memory":
                steps["memory_percent"] = 3
            if kind == "high_temperature":
                steps["temperature_c"] = 2.5
            values = {}
            for field, target in targets.items():
                prev_value = getattr(previous, field) if previous else baseline[field]
                if previous and previous.status == "down":
                    prev_value = baseline[field]
                jitter = rng.uniform(-0.7, 0.7) if field != "packet_loss_percent" else 0
                values[field] = approach(prev_value, max(0, target + jitter), steps[field], seconds)
                # An operator action demonstrates a sudden fault onset; subsequent ticks
                # continue the normal gradual signal. Network path failures can be abrupt.
                if fault and fault.immediate and kind and target != baseline[field]:
                    values[field] = round(target, 2)

            own_interfaces = [p for p in interfaces if p.device_id == profile.id]
            first_active = next((p.id for p in own_interfaces if p.admin_state == "up"), None)
            bandwidth = 0.0
            for port in own_interfaces:
                prev_port = previous_interfaces.get(port.id)
                oper_down = (
                    down
                    or port.admin_state == "down"
                    or (kind == "interface_down" and port.id == first_active)
                )
                baseline_utilization = 12 + port.id % 25 + math.sin(phase) * 4
                if kind == "path_degraded":
                    baseline_utilization = 65 + port.id % 12
                prev_util = prev_port.utilization_percent if prev_port else baseline_utilization
                utilization = (
                    0 if oper_down else approach(prev_util, baseline_utilization, 3, seconds)
                )
                errors = (prev_port.errors if prev_port else 0) + (
                    rng.randint(1, 6)
                    if kind in ("packet_loss", "path_degraded") and not oper_down
                    else 0
                )
                mbps = round(port.speed_mbps * utilization / 100, 2)
                bandwidth += mbps
                interface_samples.append(
                    InterfaceObservation(
                        interface_id=port.id,
                        recorded_at=at,
                        utilization_percent=utilization,
                        errors=errors,
                        bandwidth_mbps=mbps,
                        oper_state="down" if oper_down else "up",
                    )
                )
            if down:
                values.update(
                    cpu_percent=None,
                    memory_percent=None,
                    temperature_c=None,
                    latency_ms=None,
                    packet_loss_percent=100,
                )
            uptime = (
                0
                if down
                else (previous.uptime_seconds if previous else 86400 * (8 + profile.id)) + seconds
            )
            device_samples.append(
                DeviceObservation(
                    device_id=profile.id,
                    recorded_at=at,
                    **values,
                    bandwidth_mbps=round(bandwidth, 2),
                    uptime_seconds=uptime,
                    status="down" if down else "up",
                    health_score=0 if down else 100,
                )
            )
        return ObservationBatch(devices=device_samples, interfaces=interface_samples)
