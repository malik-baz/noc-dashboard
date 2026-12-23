from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.network.ingestion import prune_history
from app.network.models import (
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
    SimulatorState,
)
from app.simulation.engine import tick
from app.simulation.seed import seed_inventory
from app.simulation.source import SyntheticSimulator
from tests.test_network_integration import ForcedFault, count, step

pytestmark = pytest.mark.integration
AT = datetime(2026, 9, 14, 10, 0, tzinfo=UTC)


def hourly(session, device_id=1):
    return session.scalar(select(DeviceHourly).where(DeviceHourly.device_id == device_id))


def test_short_outage_survives_raw_sampling_and_retention(network_session):
    session = network_session
    step(session, AT)
    step(session, AT + timedelta(seconds=5), ForcedFault("device_unreachable"))
    step(session, AT + timedelta(seconds=10))
    step(session, AT + timedelta(seconds=15))
    row = hourly(session)
    assert (row.observed_seconds, row.up_seconds, row.down_seconds) == (15, 10, 5)
    assert row.metrics["cpu_percent"]["seconds"] == 10  # Null CPU while unreachable.
    assert row.metrics["packet_loss_percent"]["max"] == 100
    # The short outage fell entirely between the existing 15-second raw history samples.
    assert set(session.scalars(select(DeviceMetric.status).where(DeviceMetric.device_id == 1))) == {
        "up"
    }
    transitions = list(
        session.scalars(
            select(Event)
            .where(Event.device_id == 1, Event.event_type == "device_state_changed")
            .order_by(Event.occurred_at)
        )
    )
    assert [(e.previous_state, e.current_state) for e in transitions] == [
        (None, "up"),
        ("up", "down"),
        ("down", "up"),
    ]
    assert transitions[2].occurred_at - transitions[1].occurred_at == timedelta(seconds=5)
    state = session.get(SimulatorState, 1)
    state.last_cleanup_at = None
    prune_history(session, state, AT + timedelta(days=2))
    assert count(session, DeviceMetric) == 0
    assert hourly(session).down_seconds == 5
    assert session.get(Event, transitions[1].id) is not None
    assert session.scalar(select(Alarm)).resolved_at == AT + timedelta(seconds=10)


def test_gap_is_unknown_and_does_not_inflate_availability_or_downtime(network_session):
    session = network_session
    step(session, AT, ForcedFault("device_unreachable"))
    step(session, AT + timedelta(seconds=5), ForcedFault("device_unreachable"))
    step(session, AT + timedelta(hours=2))
    step(session, AT + timedelta(hours=2, seconds=5))
    windows = list(session.scalars(select(CollectionWindow).order_by(CollectionWindow.id)))
    assert len(windows) == 2
    assert sum((w.last_observed_at - w.started_at).total_seconds() for w in windows) == 10
    rows = list(session.scalars(select(DeviceHourly).where(DeviceHourly.device_id == 1)))
    assert sum(r.observed_seconds for r in rows) == 10
    assert sum(r.down_seconds for r in rows) == 5
    resume = session.scalar(
        select(Event).where(
            Event.device_id == 1,
            Event.event_type == "device_state_changed",
            Event.occurred_at == AT + timedelta(hours=2),
        )
    )
    assert resume.previous_state is None  # Recovery happened at an unknown time inside the gap.
    assert resume.current_state == "up"


def test_weighted_totals_split_hour_boundaries_without_double_counting(network_session):
    session = network_session
    start = AT + timedelta(minutes=59, seconds=55)
    step(session, start)
    first_cpu = session.get(Device, 1).cpu_percent
    step(session, start + timedelta(seconds=10))
    second_cpu = session.get(Device, 1).cpu_percent
    session.commit()
    session.expire_all()  # Read persisted JSON again, as on restart.
    assert not step(session, start + timedelta(seconds=10))
    step(session, start + timedelta(seconds=15))
    rows = list(
        session.scalars(
            select(DeviceHourly)
            .where(DeviceHourly.device_id == 1)
            .order_by(DeviceHourly.hour_start)
        )
    )
    assert [r.observed_seconds for r in rows] == [5, 10]
    assert rows[0].metrics["cpu_percent"]["weighted_sum"] == pytest.approx(first_cpu * 5)
    assert rows[1].metrics["cpu_percent"]["weighted_sum"] == pytest.approx(
        (first_cpu + second_cpu) * 5
    )
    assert rows[1].metrics["health_score"]["seconds"] == 10
    assert not seed_inventory(session)
    assert sum(r.observed_seconds for r in rows) == 15


def test_interfaces_keep_transitions_and_exclude_admin_shutdown(network_session):
    session = network_session
    step(session, AT)
    step(session, AT + timedelta(seconds=5), ForcedFault("interface_down"))
    step(session, AT + timedelta(seconds=10))
    step(session, AT + timedelta(seconds=15))
    port = session.scalar(select(Interface).where(Interface.device_id == 1).order_by(Interface.id))
    row = session.scalar(select(InterfaceHourly).where(InterfaceHourly.interface_id == port.id))
    assert row.down_seconds == 5 and row.up_seconds == 10
    transitions = list(
        session.scalars(
            select(Event)
            .where(Event.interface_id == port.id, Event.event_type == "interface_state_changed")
            .order_by(Event.occurred_at)
        )
    )
    assert [e.current_state for e in transitions] == ["up", "down", "up"]
    assert all(e.admin_state == "up" for e in transitions)
    reserved = session.scalar(select(Interface).where(Interface.admin_state == "down"))
    excluded = session.scalar(
        select(InterfaceHourly).where(InterfaceHourly.interface_id == reserved.id)
    )
    assert excluded.excluded_seconds == 15 and excluded.down_seconds == 0


def test_all_weighted_metric_fields_are_retained_with_zero_values(network_session):
    class ZeroCPU(SyntheticSimulator):
        def collect(self, *args, **kwargs):
            batch = super().collect(*args, **kwargs)
            batch.devices[0].cpu_percent = 0
            return batch

    session = network_session
    step(session, AT, ZeroCPU())
    step(session, AT + timedelta(seconds=5), ZeroCPU())
    values = hourly(session).metrics
    assert values["cpu_percent"] == {"weighted_sum": 0, "seconds": 5, "min": 0, "max": 0}
    assert set(values) == {
        "cpu_percent",
        "memory_percent",
        "latency_ms",
        "packet_loss_percent",
        "bandwidth_mbps",
        "health_score",
        "temperature_c",
    }


def test_reporting_writes_rollback_with_the_original_tick(network_session):
    session = network_session
    step(session, AT)
    with pytest.raises(RuntimeError), session.begin_nested():
        step(session, AT + timedelta(seconds=5), ForcedFault("device_unreachable"))
        raise RuntimeError("Commit failed")
    assert count(session, DeviceHourly) == 0
    assert count(session, Alarm) == 0
    assert session.scalar(select(CollectionWindow)).last_observed_at == AT
    assert session.get(SimulatorState, 1).sequence == 1
    assert session.get(Device, 1).status == "up"


def test_incident_detection_scope_severity_and_real_timeline(network_session):
    session = network_session
    step(session, AT)
    session.get(SimulatorState, 1).next_incident_at = AT + timedelta(seconds=5)
    settings = Settings(simulator_incidents=True)
    for elapsed in range(5, 96, 5):
        tick(session, SyntheticSimulator(), settings, AT + timedelta(seconds=elapsed))
    incident = session.scalar(select(Incident))
    assert incident.started_at < incident.detected_at < incident.impairment_ends_at
    assert incident.severity == "major" and incident.probable_cause
    assert incident.ended_at is None and incident.resolution is None
    for elapsed in range(100, 181, 5):
        tick(session, SyntheticSimulator(), settings, AT + timedelta(seconds=elapsed))
    assert incident.status == "resolved" and incident.resolution and incident.follow_up_actions
    assert incident.ended_at > incident.detected_at
    affected = session.scalar(select(IncidentAffectedDevice))
    assert (affected.device_name, affected.site_name) == ("CORE-SW-01", "Main Data Center")
    alarm = session.scalar(select(Alarm).where(Alarm.incident_id == incident.id))
    assert incident.detected_at == alarm.first_seen
    assert alarm.site_id == affected.site_id
    events = list(session.scalars(select(Event).where(Event.incident_id == incident.id)))
    assert {e.event_type for e in events} >= {
        "incident_started",
        "incident_detected",
        "alarm_raised",
        "impairment_ended",
        "alarm_recovered",
        "incident_recovered",
    }
    assert all(e.device_id == 51 for e in events)
    # Identity changes cannot rewrite the retained report labels.
    session.get(Device, 51).hostname = "RENAMED-CORE"
    assert affected.device_name == "CORE-SW-01" and alarm.device_name == "CORE-SW-01"


def test_critical_and_recurring_incidents_remain_separate(network_session):
    session = network_session
    step(session, AT)
    state = session.get(SimulatorState, 1)
    state.incident_count = 3  # AP offline.
    state.next_incident_at = AT + timedelta(seconds=5)
    settings = Settings(simulator_incidents=True)
    tick(session, SyntheticSimulator(), settings, AT + timedelta(seconds=5))
    first = session.scalar(select(Incident))
    assert first.severity == "critical" and first.detected_at == first.started_at
    tick(session, SyntheticSimulator(), settings, AT + timedelta(seconds=95))
    assert first.status == "resolved"
    state.incident_count = 3
    state.next_incident_at = AT + timedelta(seconds=100)
    tick(session, SyntheticSimulator(), settings, AT + timedelta(seconds=100))
    assert count(session, Incident) == 2 and count(session, IncidentAffectedDevice) == 2
    assert count(session, Alarm) == 2


def test_history_cannot_be_cascade_deleted_with_inventory(network_session):
    session = network_session
    step(session, AT)
    step(session, AT + timedelta(seconds=5))
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(delete(Device).where(Device.id == 1))
    assert hourly(session).observed_seconds == 5
