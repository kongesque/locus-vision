"""Zone counts, peak hours and the heatmap, from the saved camera events."""

import csv
import io
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from config import settings
from services.telemetry import telemetry

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

MAX_HEATMAP_POINTS = 10_000

# Zone visits are saved as an "enter" and an "exit" event. The exit has the duration.
VISITS = "count(*) FILTER (event_type = 'enter')"
DWELL = "coalesce(avg(dwell_time) FILTER (event_type = 'exit'), 0)"


def _local(time: datetime) -> datetime:
    """Events are saved in local time without a time zone."""
    return time.astimezone().replace(tzinfo=None) if time.tzinfo else time


def _where(start: datetime | None, end: datetime | None, **columns: str | None) -> tuple[str, list]:
    end = _local(end) if end else datetime.now()
    start = _local(start) if start else end - timedelta(days=7)
    parts, params = ["timestamp BETWEEN ? AND ?"], [start, end]
    for column, value in columns.items():
        if value:
            parts.append(f"{column} = ?")
            params.append(value)
    return "WHERE " + " AND ".join(parts), params


def _zone_names() -> dict[str, str]:
    with closing(sqlite3.connect(settings.database_path)) as conn:
        rows = conn.execute("SELECT zones FROM cameras WHERE zones IS NOT NULL").fetchall()
    return {
        z["id"]: z.get("name") or z["id"] for (zones,) in rows for z in json.loads(zones or "[]")
    }


@router.get("/export")
def export_analytics(
    camera_id: str | None = None,
    zone_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    format: Literal["json", "csv"] = "json",
):
    """Zone visits and dwell times (seconds) for each hour, newest first."""
    where, params = _where(start_time, end_time, camera_id=camera_id, zone_id=zone_id)
    rows = telemetry.query(
        f"SELECT time_bucket(INTERVAL 1 HOUR, timestamp) AS bucket, camera_id, zone_id, "
        f"{VISITS}, {DWELL} FROM zone_events {where} "
        "GROUP BY bucket, camera_id, zone_id ORDER BY bucket DESC, zone_id",
        params,
    )
    names = _zone_names()
    data = [
        {
            "bucket": bucket.isoformat(),
            "camera_id": camera,
            "zone_id": zone,
            "zone": names.get(zone, zone),
            "visits": visits,
            "avg_dwell_time": round(dwell, 2),
        }
        for bucket, camera, zone, visits, dwell in rows
    ]
    if format == "json":
        return {"data": data}

    output = io.StringIO()
    writer = csv.DictWriter(
        output, ["bucket", "camera_id", "zone_id", "zone", "visits", "avg_dwell_time"]
    )
    writer.writeheader()
    writer.writerows(data)
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=analytics_export.csv"},
    )


@router.get("/peak-hours")
def get_peak_hours(
    camera_id: str | None = None,
    zone_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
):
    """Zone visits by hour of the day, 0 to 23."""
    where, params = _where(start_time, end_time, camera_id=camera_id, zone_id=zone_id)
    rows = telemetry.query(
        f"SELECT hour(timestamp), {VISITS}, {DWELL} FROM zone_events {where} GROUP BY 1", params
    )
    hours = [{"hour": hour, "count": 0, "avg_dwell": 0.0} for hour in range(24)]
    for hour, visits, dwell in rows:
        hours[hour].update(count=visits, avg_dwell=round(dwell, 2))
    peak = max(hours, key=lambda h: h["count"])
    return {
        "hours": hours,
        "peak_hour": peak["hour"],
        "peak_count": peak["count"],
        "total_events": sum(h["count"] for h in hours),
    }


@router.get("/heatmap")
def get_heatmap(
    camera_id: str, start_time: datetime | None = None, end_time: datetime | None = None
):
    """Object positions relative to the picture, 0 to 1. A random sample if there are many."""
    where, params = _where(start_time, end_time, camera_id=camera_id)
    rows = telemetry.query(
        # Old versions saved pixels, which cannot be placed without the picture size.
        f"SELECT x, y FROM (SELECT x, y FROM object_tracks {where} AND x <= 1 AND y <= 1) "
        f"USING SAMPLE {MAX_HEATMAP_POINTS} ROWS",
        params,
    )
    return {"points": [{"x": x, "y": y} for x, y in rows]}
