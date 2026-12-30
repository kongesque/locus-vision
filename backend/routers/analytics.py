"""Zone visits, peak hours and the heatmap of the past."""

import csv
import io
import time
from collections import Counter
from datetime import date, datetime, timedelta
from statistics import median, stdev
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from database import connect
from services.analytics_engine import WHOLE_PICTURE
from services.history import COLUMNS, QUARTER, RETENTION_DAYS, ROWS, SAVE_WATCHED_SECONDS

Direction = Literal["in", "out"]  # of a line

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

WEEK = 7 * 86400
# For the comparison with the same weekday
WEEKS = 8
MIN_WEEKS = 3
MAX_MISSING = 0.05  # of a day, with more its counts are too low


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
    direction: Direction | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    format: Literal["json", "csv"] = "json",
):
    """
    Visits of zones and lines for each hour, newest first. Dwell times are in seconds.
    Lines have a direction instead, "in" or "out".
    """
    where, params = _where(
        start_time, end_time, camera_id=camera_id, zone_id=zone_id, direction=direction
    )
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
    names[WHOLE_PICTURE["id"]] = "Whole picture"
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


def _missing(camera_id: str, start: float, end: float) -> dict[int | None, float]:
    """
    The part of the time that a camera did not watch, 0 to 1: by hour of the day, and of
    the whole period with the key None. Only looks at whole quarters that are saved by now.
    """
    now = time.time()
    start = max(start, now - RETENTION_DAYS * 86400)
    end = min(end, now - 2 * SAVE_WATCHED_SECONDS)
    quarters = range(-int(-start // QUARTER), int(end // QUARTER))
    with connect() as conn:
        rows = conn.execute(
            "SELECT quarter, seconds FROM watched "
            "WHERE camera_id = ? AND quarter >= ? AND quarter < ?",
            (camera_id, quarters.start, quarters.stop),
        ).fetchall()
    watched = {row["quarter"]: min(row["seconds"] / QUARTER, 1) for row in rows}
    total: Counter[int | None] = Counter()
    seen: Counter[int | None] = Counter()
    for quarter in quarters:
        for key in (datetime.fromtimestamp(quarter * QUARTER).hour, None):
            total[key] += 1
            seen[key] += watched.get(quarter, 0)
    return {key: round(1 - seen[key] / n, 3) for key, n in total.items()}


@router.get("/peak-hours")
def get_peak_hours(
    camera_id: str,
    zone_id: str,
    direction: Direction | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
):
    """
    Visits of a zone or line by hour of the day, 0 to 23. Without a direction, a line has
    both. "missing" is the part of the time that the camera did not watch, 0 to 1. Fewer
    visits in such an hour do not mean that fewer came.
    """
    where, params = _where(
        start_time, end_time, camera_id=camera_id, zone_id=zone_id, direction=direction
    )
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
    missing = _missing(camera_id, *params[:2])
    for row in hours:
        row["missing"] = missing.get(row["hour"], 0)
    peak = max(hours, key=lambda h: h["count"])
    return {
        "hours": hours,
        "peak_hour": peak["hour"],
        "peak_count": peak["count"],
        "total_events": sum(h["count"] for h in hours),
        "missing": missing.get(None, 0),
    }


def _is_unusual(count: int, past: list[int]) -> bool:
    """
    Whether a count is far from the past ones. In a simulation with random days, 2 to 400
    visits and 3 to 8 weeks, this was wrong about a normal day in 3 to 11% of the cases.
    """
    usual, weeks = median(past), len(past)
    spread = stdev(past) * (1.8 + 1.6 / (weeks - 2))  # with fewer weeks it is less certain
    return abs(count - usual) > max(spread, 2 * max(usual, 1) ** 0.5, usual / 4)


@router.get("/usual")
def get_usual(camera_id: str, zone_id: str, day: date, direction: Direction | None = None):
    """
    A day of a zone or line compared with the same weekday in the last 8 weeks. Today is
    compared up to this time of the day. Leaves out days when the camera was off or counted
    in another way.
    "usual" and "hours" are null with fewer than 3 such weeks.
    """
    start = datetime(day.year, day.month, day.day)
    end = min(datetime.now(), start + timedelta(days=1))
    is_today = end < start + timedelta(days=1)
    with connect() as conn:
        camera = conn.execute(
            "SELECT counting_since FROM cameras WHERE id = ?", (camera_id,)
        ).fetchone()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")

    def is_complete(first: datetime, last: datetime) -> bool:
        missing = _missing(camera_id, first.timestamp(), last.timestamp()).get(None, 0)
        return first.timestamp() >= camera["counting_since"] and missing <= MAX_MISSING

    def counts(week: int) -> tuple[int, list[int]]:
        """Visits until the time of `end`, and by hour. The hour of `end` stops there too."""
        first = start - timedelta(weeks=week)
        times = (end - timedelta(weeks=week), first, first + timedelta(days=1))
        with connect() as conn:
            rows = conn.execute(
                """SELECT CAST(strftime('%H', time, 'unixepoch', 'localtime') AS INTEGER) AS hour,
                          count(*) AS visits, sum(time < ?) AS before
                   FROM visits WHERE time >= ? AND time < ? AND camera_id = ? AND zone_id = ?
                   AND direction IS coalesce(?, direction) GROUP BY hour""",
                (*(t.timestamp() for t in times), camera_id, zone_id, direction),
            ).fetchall()
        hours = [0] * 24
        for row in rows:
            same_hour = is_today and row["hour"] == end.hour
            hours[row["hour"]] = row["before"] if same_hour else row["visits"]
        return sum(row["before"] for row in rows), hours

    days = [start - timedelta(weeks=week) for week in range(1, WEEKS + 1)]
    weeks = [w for w, d in enumerate(days, 1) if is_complete(d, d + timedelta(days=1))]
    result = {
        "complete": is_complete(start, end),
        "weeks": len(weeks),
        "min_weeks": MIN_WEEKS,
        "until_hour": end.hour if is_today else 23,
        "usual": None,
        "unusual": None,
        "hours": None,
    }
    if result["complete"] and len(weeks) >= MIN_WEEKS:
        count, _ = counts(0)
        past = [counts(week) for week in weeks]
        totals = [total for total, _ in past]
        result["usual"] = round(median(totals))
        result["hours"] = [median(hour) for hour in zip(*(hours for _, hours in past))]
        if _is_unusual(count, totals):
            result["unusual"] = "more" if count > median(totals) else "fewer"
    return result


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
