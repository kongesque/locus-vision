"""Zone visits, peak hours and the heatmap of the past."""

import csv
import io
import time
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from database import connect
from services.history import COLUMNS, ROWS

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

WEEK = 7 * 86400


def _where(start: datetime | None, end: datetime | None, **columns: str | None) -> tuple[str, list]:
    end_time = end.timestamp() if end else time.time()
    start_time = start.timestamp() if start else end_time - WEEK
    parts, params = ["time BETWEEN ? AND ?"], [start_time, end_time]
    for column, value in columns.items():
        if value:
            parts.append(f"{column} = ?")
            params.append(value)
    return "WHERE " + " AND ".join(parts), params


@router.get("/export")
def export_analytics(
    camera_id: str | None = None,
    zone_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    format: Literal["json", "csv"] = "json",
):
    """
    Visits of zones and lines for each hour, newest first. Dwell times are in seconds.
    Lines have a direction instead: "in" is from A to B.
    """
    where, params = _where(start_time, end_time, camera_id=camera_id, zone_id=zone_id)
    with connect() as conn:
        data = conn.execute(
            f"""SELECT strftime('%Y-%m-%dT%H:00:00', time, 'unixepoch', 'localtime') AS bucket,
                       camera_id, zone_id, zone_id AS zone, direction,
                       count(*) AS visits, round(avg(seconds), 2) AS avg_dwell_time
                FROM visits {where}
                GROUP BY bucket, camera_id, zone_id, direction
                ORDER BY bucket DESC, zone_id, direction""",
            params,
        ).fetchall()
        cameras = conn.execute("SELECT zones FROM cameras").fetchall()
    names = {zone["id"]: zone["name"] for c in cameras for zone in c["zones"]}
    for row in data:
        row["zone"] = names.get(row["zone_id"]) or row["zone_id"]
    if format == "json":
        return {"data": data}

    output = io.StringIO()
    columns = ["bucket", "camera_id", "zone_id", "zone", "direction", "visits", "avg_dwell_time"]
    writer = csv.DictWriter(output, columns)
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
    """Visits by hour of the day, 0 to 23."""
    where, params = _where(start_time, end_time, camera_id=camera_id, zone_id=zone_id)
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT CAST(strftime('%H', time, 'unixepoch', 'localtime') AS INTEGER) AS hour,
                       count(*) AS count, round(coalesce(avg(seconds), 0), 2) AS avg_dwell
                FROM visits {where} GROUP BY hour""",
            params,
        ).fetchall()
    hours = [{"hour": hour, "count": 0, "avg_dwell": 0.0} for hour in range(24)]
    for row in rows:
        hours[row["hour"]] = row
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
    """How often objects were in each cell of the picture. Cells without objects are left out."""
    _, (start, end) = _where(start_time, end_time)
    with connect() as conn:
        rows = conn.execute(
            "SELECT cell, sum(count) AS count FROM heatmap "
            "WHERE camera_id = ? AND hour BETWEEN ? AND ? GROUP BY cell",
            (camera_id, start // 3600, end // 3600),
        ).fetchall()
    points = [
        {"x": r["cell"] % COLUMNS, "y": r["cell"] // COLUMNS, "count": r["count"]} for r in rows
    ]
    return {"columns": COLUMNS, "rows": ROWS, "points": points}
