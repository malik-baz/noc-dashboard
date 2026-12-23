from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.network.alarm_rules import evaluate_conditions
from app.network.contracts import DeviceProfile, Fault, InterfaceProfile
from app.simulation.source import SyntheticSimulator

AT = datetime(2026, 9, 14, tzinfo=UTC)
DEVICE = DeviceProfile(
    id=1,
    hostname="EDGE-RTR-RUH-01",
    management_ip="10.10.0.11",
    device_type="router",
    site_id=1,
)
PORTS = [
    InterfaceProfile(id=1, device_id=1, admin_state="up", speed_mbps=1000),
    InterfaceProfile(id=2, device_id=1, admin_state="down", speed_mbps=1000),
]


def collect(previous=None, sequence=1, fault=None):
    return SyntheticSimulator().collect(
        [DEVICE],
        PORTS,
        {d.device_id: d for d in previous.devices} if previous else {},
        {p.interface_id: p for p in previous.interfaces} if previous else {},
        seed=2026,
        sequence=sequence,
        at=AT + timedelta(seconds=sequence * 5),
        seconds=5,
        fault=fault,
    )


@pytest.mark.parametrize("address", ["8.8.8.8", "127.0.0.1", "169.254.1.1", "192.0.2.1", "::1"])
def test_source_contract_rejects_non_rfc1918_addresses(address):
    with pytest.raises(ValidationError):
        DeviceProfile.model_validate({**DEVICE.model_dump(), "management_ip": address})


@pytest.mark.parametrize("address", ["10.255.255.254", "172.16.0.1", "192.168.1.1"])
def test_source_contract_accepts_rfc1918(address):
    assert (
        str(
            DeviceProfile.model_validate(
                {**DEVICE.model_dump(), "management_ip": address}
            ).management_ip
        )
        == address
    )


def test_reproducible_smooth_bounded_baselines():
    previous = collect()
    assert previous == collect()
    for sequence in range(2, 101):
        batch = collect(previous, sequence)
        current, old = batch.devices[0], previous.devices[0]
        assert abs(current.cpu_percent - old.cpu_percent) <= 3.01
        assert abs(current.memory_percent - old.memory_percent) <= 1.21
        assert current.uptime_seconds == old.uptime_seconds + 5
        assert current.bandwidth_mbps == round(sum(p.bandwidth_mbps for p in batch.interfaces), 2)
        assert batch.interfaces[1].oper_state == "down"
        assert batch.interfaces[1].bandwidth_mbps == 0
        assert not evaluate_conditions(
            current,
            DEVICE.hostname,
            DEVICE.device_type,
            PORTS,
            {p.interface_id: p for p in batch.interfaces},
            {},
        )
        previous = batch


@pytest.mark.parametrize(
    "kind,alarm_type",
    [
        ("high_cpu", "high_cpu"),
        ("high_memory", "high_memory"),
        ("packet_loss", "packet_loss"),
        ("high_temperature", "high_temperature"),
        ("high_latency", "high_latency"),
        ("interface_down", "interface_down"),
        ("device_unreachable", "device_unreachable"),
    ],
)
def test_every_fault_raises_and_recovers_within_demo_timing(kind, alarm_type):
    batch = collect()
    conditions = {}
    raised = set()
    for sequence in range(2, 20):  # 90 seconds of impairment
        batch = collect(batch, sequence, Fault(kind=kind, device_id=1))
        conditions = evaluate_conditions(
            batch.devices[0],
            DEVICE.hostname,
            DEVICE.device_type,
            PORTS,
            {p.interface_id: p for p in batch.interfaces},
            conditions,
        )
        raised.update(c.alarm_type for c in conditions.values())
    assert alarm_type in raised
    if kind == "packet_loss":
        assert "high_latency" in raised
        assert batch.interfaces[0].errors > 0
    if kind == "device_unreachable":
        device = batch.devices[0]
        assert device.cpu_percent is None and device.latency_ms is None
        assert device.packet_loss_percent == 100 and device.bandwidth_mbps == 0
        assert device.health_score == 0 and device.uptime_seconds == 0
    for sequence in range(20, 81):
        batch = collect(batch, sequence)
        conditions = evaluate_conditions(
            batch.devices[0],
            DEVICE.hostname,
            DEVICE.device_type,
            PORTS,
            {p.interface_id: p for p in batch.interfaces},
            conditions,
        )
    assert not conditions


def test_cpu_hysteresis_and_missing_telemetry_is_not_recovery():
    batch = collect()
    sample = batch.devices[0]
    ports = {p.interface_id: p for p in batch.interfaces}
    previous = {}
    for cpu, expected in [(81, True), (79, True), (73, True), (72, False), (79, False)]:
        sample.cpu_percent = cpu
        previous = evaluate_conditions(sample, "TEST-SW", "switch", PORTS, ports, previous)
        assert bool(previous) == expected
    sample.cpu_percent = 90
    previous = evaluate_conditions(sample, "TEST-SW", "switch", PORTS, ports, {})
    sample.status = "down"
    sample.cpu_percent = None
    previous = evaluate_conditions(sample, "TEST-AP", "access_point", PORTS, ports, previous)
    assert {c.alarm_type for c in previous.values()} == {"high_cpu", "wireless_ap_offline"}


@pytest.mark.parametrize("seconds", [2, 5, 30])
@pytest.mark.parametrize("kind", ["high_cpu", "high_memory", "high_temperature"])
def test_fault_ramps_follow_elapsed_time_at_supported_tick_intervals(seconds, kind):
    source = SyntheticSimulator()
    batch = collect()
    conditions = {}
    for sequence in range(1, 90 // seconds + 1):
        batch = source.collect(
            [DEVICE],
            PORTS,
            {1: batch.devices[0]},
            {p.interface_id: p for p in batch.interfaces},
            seed=2026,
            sequence=sequence,
            at=AT + timedelta(seconds=sequence * seconds),
            seconds=seconds,
            fault=Fault(kind=kind, device_id=1),
        )
        conditions = evaluate_conditions(
            batch.devices[0],
            DEVICE.hostname,
            DEVICE.device_type,
            PORTS,
            {p.interface_id: p for p in batch.interfaces},
            conditions,
        )
    assert kind in {c.alarm_type for c in conditions.values()}
