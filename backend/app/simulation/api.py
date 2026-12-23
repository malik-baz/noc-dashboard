from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.service import AdminUser, current_user
from app.core.config import get_settings
from app.database.session import get_session
from app.network.api import no_cache
from app.network.models import Device, Event, Incident, IncidentAffectedDevice, SimulatorState, Site
from app.network.queries import simulator_status
from app.network.schemas import DeviceRead, IncidentRead, SimulatorRead
from app.services.live import publish_change
from app.simulation.engine import tick
from app.simulation.scenarios import SCENARIOS, scenario_scope
from app.simulation.source import SyntheticSimulator

DB = Annotated[Session, Depends(get_session)]
router = APIRouter(
    prefix="/api/v1/demo",
    tags=["Demo scenarios"],
    dependencies=[Depends(no_cache), Depends(current_user)],
)


class DemoAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario: Literal[
        "wan_outage",
        "core_switch_failure",
        "high_cpu",
        "packet_loss",
        "ap_failures",
        "site_outage",
        "normal",
        "reset",
    ]


class ScenarioRead(BaseModel):
    id: str
    title: str
    root: str
    description: str


class DemoRead(BaseModel):
    demo_mode: bool
    simulator: SimulatorRead
    scenarios: list[ScenarioRead]
    active_incident: IncidentRead | None
    affected_devices: list[DeviceRead]


@router.get("/status", response_model=DemoRead)
def demo_status(session: DB):
    state = session.get(SimulatorState, 1)
    if state is None:
        raise HTTPException(503, "Simulator is not initialized")
    incident = session.scalar(
        select(Incident).where(Incident.status == "active").order_by(Incident.id)
    )
    affected = (
        list(
            session.scalars(
                select(Device)
                .where(
                    Device.id.in_(
                        select(IncidentAffectedDevice.device_id).where(
                            IncidentAffectedDevice.incident_id == incident.id
                        )
                    )
                )
                .order_by(Device.id)
            )
        )
        if incident
        else []
    )
    return DemoRead(
        demo_mode=state.demo_mode,
        simulator=simulator_status(session),
        scenarios=[
            ScenarioRead(id=key, title=title, root=root, description=description)
            for key, (title, root, description) in SCENARIOS.items()
        ],
        active_incident=IncidentRead.model_validate(incident) if incident else None,
        affected_devices=[DeviceRead.model_validate(d) for d in affected],
    )


@router.post("/actions", response_model=DemoRead)
def demo_action(body: DemoAction, session: DB, user: AdminUser, request: Request):
    # Serialize commands with the runner. Its skip-locked tick retries after this commits.
    state = session.scalar(select(SimulatorState).where(SimulatorState.id == 1).with_for_update())
    if state is None:
        raise HTTPException(503, "Simulator is not initialized")
    now = datetime.now(UTC)
    if state.last_tick_at and now <= state.last_tick_at:
        raise HTTPException(409, "An observation is already in progress. Retry shortly")
    active = session.scalar(
        select(Incident).where(Incident.status == "active").order_by(Incident.id)
    )
    reset = body.scenario in ("normal", "reset")
    if active and not reset:
        raise HTTPException(
            409, "Recover the active incident with Normal Operations before starting another"
        )
    state.demo_mode = True
    state.automatic_incidents = False
    if reset:
        if active:
            active.impairment_ends_at = now
    else:
        try:
            root, affected = scenario_scope(session, body.scenario)
        except ValueError:
            raise HTTPException(503, "Demo inventory unavailable") from None
        title, _, description = SCENARIOS[body.scenario]
        active = Incident(
            device_id=root.id,
            kind=body.scenario,
            title=f"Demo {title} · {root.hostname}",
            status="active",
            started_at=now,
            impairment_ends_at=now + timedelta(minutes=15),
            probable_cause=description,
            impact=f"{len(affected)} synthetic devices affected. {description}",
            follow_up_actions=[
                "Inspect the root device, correlated alarms and topology.",
                "Compare current telemetry with pre-incident history.",
                "Use Normal Operations to restore service and verify recovery.",
            ],
        )
        session.add(active)
        session.flush()
        for device in affected:
            site = session.get(Site, device.site_id)
            session.add(
                IncidentAffectedDevice(
                    incident_id=active.id,
                    device_id=device.id,
                    site_id=site.id,
                    device_name=device.hostname,
                    site_name=site.name,
                    first_observed_at=now,
                )
            )
    session.add(
        Event(
            device_id=active.device_id if active else None,
            incident_id=active.id if active else None,
            event_type="demo_reset" if reset else "incident_started",
            severity="info" if reset else "warning",
            message=f"{user.username} requested {body.scenario.replace('_', ' ')}. "
            "Scheduled faults paused; synthetic lab only.",
            occurred_at=now,
        )
    )
    session.flush()
    if not tick(session, SyntheticSimulator(), get_settings(), now, force=True, reset=reset):
        raise HTTPException(409, "Simulator busy; retry shortly")
    session.commit()
    publish_change(request.app.state.redis, "tick")
    return demo_status(session)
