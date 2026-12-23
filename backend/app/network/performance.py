"""Bounded monitoring chart aggregation; no reporting or AI-generated queries."""

from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import case, func, select

from app.auth.service import current_user
from app.network.api import DB, PositiveId
from app.network.models import (
    Device,
    DeviceHourly,
    DeviceMetric,
    Interface,
    InterfaceHourly,
    InterfaceMetric,
    Site,
)
from app.network.queries import require_device

router = APIRouter(prefix="/api/v1", tags=["Metrics"], dependencies=[Depends(current_user)])
KEYS = ("cpu_percent", "memory_percent", "latency_ms", "packet_loss_percent", "bandwidth_mbps")


class Point(BaseModel):
    recorded_at: datetime
    cpu_percent: float | None = None
    memory_percent: float | None = None
    latency_ms: float | None = None
    packet_loss_percent: float | None = None
    bandwidth_mbps: float | None = None
    interface_bandwidth_mbps: float | None = None
    interface_errors_per_second: float | None = None
    availability_percent: float | None = None


class PerformanceRead(BaseModel):
    since: datetime
    until: datetime
    resolution_seconds: int
    aggregation: str
    scope_devices: int
    populated_buckets: int
    items: list[Point]


@router.get("/performance", response_model=PerformanceRead)
def performance(
    session: DB,
    time_range: Literal["15m", "1h", "6h", "24h", "7d"] = "1h",
    site_id: PositiveId | None = None,
    device_id: PositiveId | None = None,
):
    if device_id:
        require_device(session, device_id)
    if site_id and session.get(Site, site_id) is None:
        raise HTTPException(404, "Site not found")
    minutes, step = {
        "15m": (15, 15),
        "1h": (60, 60),
        "6h": (360, 300),
        "24h": (1440, 3600),
        "7d": (10080, 3600),
    }[time_range]
    until = datetime.now(UTC)
    # Align the start inward: never include an entire hourly bucket outside the requested range.
    start = until - timedelta(minutes=minutes)
    since = datetime.fromtimestamp(((int(start.timestamp()) + step - 1) // step) * step, UTC)
    ids_query = select(Device.id)
    if device_id:
        ids_query = ids_query.where(Device.id == device_id)
    if site_id:
        ids_query = ids_query.where(Device.site_id == site_id)
    ids = list(session.scalars(ids_query))
    points = {
        int(t.timestamp()): Point(recorded_at=t)
        for t in (since + timedelta(seconds=step * i) for i in range(minutes * 60 // step + 1))
        if t <= until
    }
    populated = set()
    if step == 3600:
        rows = session.scalars(
            select(DeviceHourly).where(
                DeviceHourly.device_id.in_(ids),
                DeviceHourly.hour_start >= since,
                DeviceHourly.hour_start <= until,
            )
        )
        aggregates = {}
        for row in rows:
            if site_id and row.site_id != site_id:
                continue
            key = int(row.hour_start.timestamp())
            a = aggregates.setdefault(key, {k: [0.0, 0.0] for k in (*KEYS, "availability_percent")})
            for k in KEYS:
                stat = row.metrics.get(k, {})
                a[k][0] += stat.get("weighted_sum", 0)
                a[k][1] += stat.get("seconds", 0)
            a["availability_percent"][0] += 100 * (row.up_seconds + row.degraded_seconds)
            a["availability_percent"][1] += row.up_seconds + row.degraded_seconds + row.down_seconds
        for key, values in aggregates.items():
            if key in points:
                populated.add(key)
                for k, (total, duration) in values.items():
                    setattr(points[key], k, round(total / duration, 3) if duration else None)
        ports = session.scalars(
            select(InterfaceHourly).where(
                InterfaceHourly.device_id.in_(ids),
                InterfaceHourly.hour_start >= since,
                InterfaceHourly.hour_start <= until,
            )
        )
        port_values = {}
        for row in ports:
            if site_id and row.site_id != site_id:
                continue
            if row.observed_seconds <= row.excluded_seconds:
                continue
            stat = row.metrics.get("bandwidth_mbps", {})
            v = port_values.setdefault(int(row.hour_start.timestamp()), [0, 0])
            v[0] += stat.get("weighted_sum", 0)
            v[1] += stat.get("seconds", 0)
        for key, (total, duration) in port_values.items():
            if key in points and duration:
                points[key].interface_bandwidth_mbps = round(total / duration, 3)
        aggregation = (
            "Hourly duration-weighted means over observed time; degraded devices count as "
            "reachable. Partial hours and collection gaps are not extrapolated. "
            "Interface error rates require raw history (15m–6h)."
        )
    else:
        bucket = (func.floor(func.extract("epoch", DeviceMetric.recorded_at) / step) * step).label(
            "bucket"
        )
        availability = case(
            (DeviceMetric.status.in_(["up", "degraded"]), 100.0),
            (DeviceMetric.status == "down", 0.0),
            else_=None,
        )
        rows = session.execute(
            select(
                bucket,
                *(func.avg(getattr(DeviceMetric, k)).label(k) for k in KEYS),
                func.avg(availability).label("availability_percent"),
            )
            .where(
                DeviceMetric.device_id.in_(ids),
                DeviceMetric.recorded_at >= since,
                DeviceMetric.recorded_at <= until,
            )
            .group_by(bucket)
        )
        for row in rows.mappings():
            key = int(row["bucket"])
            if key in points:
                populated.add(key)
                for k in (*KEYS, "availability_percent"):
                    setattr(points[key], k, round(float(row[k]), 3) if row[k] is not None else None)
        # Counter differences are computed per interface before bucketing. Gaps/resets are excluded.
        port_ids = select(Interface.id).where(
            Interface.device_id.in_(ids), Interface.admin_state == "up"
        )
        raw = (
            select(
                InterfaceMetric.recorded_at,
                InterfaceMetric.bandwidth_mbps,
                (
                    InterfaceMetric.errors
                    - func.lag(InterfaceMetric.errors).over(
                        partition_by=InterfaceMetric.interface_id,
                        order_by=InterfaceMetric.recorded_at,
                    )
                ).label("delta"),
                func.extract(
                    "epoch",
                    InterfaceMetric.recorded_at
                    - func.lag(InterfaceMetric.recorded_at).over(
                        partition_by=InterfaceMetric.interface_id,
                        order_by=InterfaceMetric.recorded_at,
                    ),
                ).label("seconds"),
            )
            .where(
                InterfaceMetric.interface_id.in_(port_ids),
                InterfaceMetric.recorded_at >= since - timedelta(seconds=300),
                InterfaceMetric.recorded_at <= until,
            )
            .subquery()
        )
        pb = (func.floor(func.extract("epoch", raw.c.recorded_at) / step) * step).label("bucket")
        rate = case(
            (
                (raw.c.delta >= 0) & (raw.c.seconds > 0) & (raw.c.seconds <= 30),
                raw.c.delta / raw.c.seconds,
            ),
            else_=None,
        )
        for row in session.execute(
            select(pb, func.avg(raw.c.bandwidth_mbps), func.avg(rate))
            .where(raw.c.recorded_at >= since)
            .group_by(pb)
        ):
            if int(row[0]) in points:
                p = points[int(row[0])]
                p.interface_bandwidth_mbps = float(row[1]) if row[1] is not None else None
                p.interface_errors_per_second = float(row[2]) if row[2] is not None else None
        aggregation = (
            "Sample means; availability is the percentage of known samples reachable "
            "(up or degraded). Interface metrics are mean per enabled port; error counters "
            "exclude resets and gaps over 30 seconds. Raw history is retention-limited."
        )
    return PerformanceRead(
        since=since,
        until=until,
        resolution_seconds=step,
        aggregation=aggregation,
        scope_devices=len(ids),
        populated_buckets=len(populated),
        items=list(points.values()),
    )
