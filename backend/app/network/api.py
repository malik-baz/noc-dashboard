from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import String, case, cast, func, or_, select
from sqlalchemy.orm import Session

from app.auth.service import AdminUser, current_user
from app.database.session import get_session
from app.network.contracts import DeviceObservation, DeviceStatus, DeviceType, Severity
from app.network.models import (
    Alarm,
    Device,
    DeviceMetric,
    Event,
    Incident,
    IncidentAffectedDevice,
    Interface,
    InterfaceMetric,
    SimulatorState,
    TopologyLink,
)
from app.network.queries import network_summary, require_device, simulator_status, site_summaries
from app.network.schemas import (
    AlarmRead,
    DeviceRead,
    EventRead,
    IncidentRead,
    InterfaceHistoryItem,
    InterfaceRead,
    MetricHistory,
    NetworkSummary,
    Page,
    SimulatorRead,
    SiteRead,
    TopologyRead,
)
from app.services.live import publish_change

DB = Annotated[Session, Depends(get_session)]
PositiveId = Annotated[int, Query(gt=0)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=100000)]


def no_cache(response: Response):
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/v1", dependencies=[Depends(no_cache), Depends(current_user)])


@router.get("/devices", response_model=Page[DeviceRead], tags=["Devices"])
def devices(
    session: DB,
    site_id: PositiveId | None = None,
    status: DeviceStatus | None = None,
    device_type: DeviceType | None = None,
    severity: Severity | None = None,
    search: Annotated[str, Query(max_length=80)] = "",
    sort_by: Literal["hostname", "cpu", "memory", "health", "latency", "status"] = "hostname",
    order: Literal["asc", "desc"] = "asc",
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = select(Device)
    if site_id is not None:
        query = query.where(Device.site_id == site_id)
    if status:
        query = query.where(Device.status == status)
    if device_type:
        query = query.where(Device.device_type == device_type)
    if search:
        # Escape LIKE metacharacters; all predicates remain bound SQLAlchemy parameters.
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(
            or_(
                Device.hostname.ilike(f"%{escaped}%", escape="\\"),
                cast(Device.management_ip, String).ilike(f"%{escaped}%", escape="\\"),
            )
        )
    if severity:
        query = query.where(
            Device.id.in_(
                select(Alarm.device_id).where(Alarm.status == "active", Alarm.severity == severity)
            )
        )
    column = {
        "hostname": Device.hostname,
        "cpu": Device.cpu_percent,
        "memory": Device.memory_percent,
        "health": Device.health_score,
        "latency": Device.latency_ms,
        "status": Device.status,
    }[sort_by]
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by((column.desc() if order == "desc" else column.asc()).nulls_last(), Device.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/devices/{device_id}", response_model=DeviceRead, tags=["Devices"])
def device_detail(device_id: int, session: DB):
    return require_device(session, device_id)


@router.get("/devices/{device_id}/interfaces", response_model=list[InterfaceRead], tags=["Devices"])
def device_interfaces(device_id: int, session: DB):
    require_device(session, device_id)
    return session.scalars(
        select(Interface).where(Interface.device_id == device_id).order_by(Interface.id)
    ).all()


@router.get("/devices/{device_id}/metrics", response_model=MetricHistory, tags=["Metrics"])
def device_metrics(
    device_id: int,
    session: DB,
    time_range: Literal["15m", "1h", "6h", "24h", "7d"] = "1h",
    limit: Annotated[int, Query(ge=1, le=1000)] = 500,
):
    require_device(session, device_id)
    until = datetime.now(UTC)
    since = until - timedelta(
        minutes={"15m": 15, "1h": 60, "6h": 360, "24h": 1440, "7d": 10080}[time_range]
    )
    rows = list(
        session.scalars(
            select(DeviceMetric)
            .where(
                DeviceMetric.device_id == device_id,
                DeviceMetric.recorded_at >= since,
                DeviceMetric.recorded_at <= until,
            )
            .order_by(DeviceMetric.recorded_at.desc())
            .limit(limit + 1)
        )
    )
    return MetricHistory(
        device_id=device_id,
        since=since,
        until=until,
        limit=limit,
        truncated=len(rows) > limit,
        items=[DeviceObservation.model_validate(r) for r in reversed(rows[:limit])],
    )


@router.get(
    "/interfaces/{interface_id}/metrics",
    response_model=Page[InterfaceHistoryItem],
    tags=["Metrics"],
)
def interface_metrics(interface_id: int, session: DB, limit: Limit = 100, offset: Offset = 0):
    if session.get(Interface, interface_id) is None:
        raise HTTPException(404, "Interface not found")
    query = select(InterfaceMetric).where(InterfaceMetric.interface_id == interface_id)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by(InterfaceMetric.recorded_at.desc()).offset(offset).limit(limit)
    ).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/alarms", response_model=Page[AlarmRead], tags=["Alarms"])
def alarms(
    session: DB,
    severity: Severity | None = None,
    status: Literal["active", "resolved", "all"] = "active",
    device_id: PositiveId | None = None,
    site_id: PositiveId | None = None,
    search: Annotated[str, Query(max_length=80)] = "",
    acknowledged: bool | None = None,
    sort_by: Literal["first_seen", "last_updated", "severity", "device"] = "first_seen",
    order: Literal["asc", "desc"] = "desc",
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = select(Alarm)
    if severity:
        query = query.where(Alarm.severity == severity)
    if status != "all":
        query = query.where(Alarm.status == status)
    if device_id:
        require_device(session, device_id)
        query = query.where(Alarm.device_id == device_id)
    if site_id:
        query = query.where(Alarm.device_id.in_(select(Device.id).where(Device.site_id == site_id)))
    if acknowledged is not None:
        query = query.where(Alarm.acknowledged == acknowledged)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(
            or_(
                Alarm.message.ilike(f"%{escaped}%", escape="\\"),
                Alarm.device_name.ilike(f"%{escaped}%", escape="\\"),
            )
        )
    column = {
        "first_seen": Alarm.first_seen,
        "last_updated": Alarm.last_updated,
        "device": Alarm.device_name,
        "severity": case(
            (Alarm.severity == "critical", 4),
            (Alarm.severity == "major", 3),
            (Alarm.severity == "warning", 2),
            else_=1,
        ),
    }[sort_by]
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by(column.desc() if order == "desc" else column.asc(), Alarm.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/events", response_model=Page[EventRead], tags=["Events"])
def events(
    session: DB,
    device_id: PositiveId | None = None,
    minutes: Annotated[int, Query(ge=1, le=10080)] = 60,
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = select(Event).where(Event.occurred_at >= datetime.now(UTC) - timedelta(minutes=minutes))
    if device_id:
        require_device(session, device_id)
        query = query.where(Event.device_id == device_id)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by(Event.occurred_at.desc(), Event.id.desc()).offset(offset).limit(limit)
    ).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/incidents", response_model=Page[IncidentRead], tags=["Incidents"])
def incidents(
    session: DB, device_id: PositiveId | None = None, limit: Limit = 50, offset: Offset = 0
):
    query = select(Incident)
    if device_id:
        require_device(session, device_id)
        query = query.where(
            or_(
                Incident.device_id == device_id,
                Incident.id.in_(
                    select(IncidentAffectedDevice.incident_id).where(
                        IncidentAffectedDevice.device_id == device_id
                    )
                ),
            )
        )
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by(Incident.started_at.desc(), Incident.id.desc()).offset(offset).limit(limit)
    ).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/sites", response_model=list[SiteRead], tags=["Sites"])
def sites(session: DB):
    return site_summaries(session)


@router.get("/network/summary", response_model=NetworkSummary, tags=["Network"])
def summary(session: DB):
    return network_summary(session)


@router.get("/simulator/status", response_model=SimulatorRead, tags=["Simulator"])
def simulator(session: DB):
    return simulator_status(session)


@router.get("/topology", response_model=TopologyRead, tags=["Topology"])
def topology(session: DB, site_id: PositiveId | None = None):
    sites = site_summaries(session)
    if site_id is not None and not any(site.id == site_id for site in sites):
        raise HTTPException(404, "Site not found")
    node_query = select(Device).order_by(Device.site_id, Device.id)
    if site_id is not None:
        node_query = node_query.where(Device.site_id == site_id)
        sites = [site for site in sites if site.id == site_id]
    nodes = list(session.scalars(node_query))
    node_ids = {node.id for node in nodes}
    links = list(
        session.scalars(
            select(TopologyLink)
            .where(
                TopologyLink.source_device_id.in_(node_ids),
                TopologyLink.target_device_id.in_(node_ids),
            )
            .order_by(TopologyLink.id)
        )
    )
    observed = max((node.observed_at for node in nodes if node.observed_at), default=None)
    return {"observed_at": observed, "sites": sites, "nodes": nodes, "links": links}


@router.post("/alarms/{alarm_id}/{action}", response_model=AlarmRead, tags=["Alarms"])
def update_alarm(
    alarm_id: int,
    action: Literal["acknowledge", "resolve"],
    session: DB,
    user: AdminUser,
    request: Request,
):
    """Operator closure is audited separately from physical recovery; persistent faults re-alarm."""
    session.scalar(select(SimulatorState).where(SimulatorState.id == 1).with_for_update())
    alarm = session.get(Alarm, alarm_id)
    if alarm is None:
        raise HTTPException(404, "Alarm not found")
    if alarm.status == "resolved" or (action == "acknowledge" and alarm.acknowledged):
        return alarm
    now = datetime.now(UTC)
    if action == "acknowledge":
        alarm.acknowledged = True
        alarm.acknowledged_by = user.username
    else:
        alarm.status = "resolved"
        alarm.resolved_at = now
        alarm.resolution_source = "operator"
    alarm.last_updated = now
    session.add(
        Event(
            device_id=alarm.device_id,
            incident_id=alarm.incident_id,
            site_id=alarm.site_id,
            device_name=alarm.device_name,
            site_name=alarm.site_name,
            interface_id=alarm.interface_id,
            event_type="alarm_acknowledged" if action == "acknowledge" else "alarm_operator_closed",
            severity="info",
            occurred_at=now,
            message=(
                f"Alarm #{alarm.id} acknowledged by {user.username}."
                if action == "acknowledge"
                else f"Alarm #{alarm.id} closed for demo by {user.username}; "
                "persistent conditions will re-alarm."
            ),
        )
    )
    session.commit()
    publish_change(request.app.state.redis, "alarm")
    return alarm
