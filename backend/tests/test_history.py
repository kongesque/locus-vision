"""Saved visits, the heatmap and the analytics API."""

import time
from datetime import datetime, timedelta, timezone

import pytest
from conftest import query

from database import connect
from services import history
from services.analytics_engine import FrameResult
from services.history import COLUMNS, ROWS, CameraHistory

DAY = datetime(2026, 3, 1)
ZONES = [{"id": "z"}, {"id": "l", "type": "line"}]


def add_visits(when: datetime, count: int, camera="cam1", zone="z1", seconds=5.0, direction=None):
    with connect() as conn:
        conn.executemany(
            "INSERT INTO visits VALUES (?, ?, ?, ?, ?)",
            [(camera, zone, when.timestamp(), seconds, direction)] * count,
        )


def get(api, name: str, **params) -> dict:
    period = {"start_time": DAY.isoformat(), "end_time": (DAY + timedelta(days=1)).isoformat()}
    res = api.get(f"/api/analytics/{name}", params={**period, **params})
    assert res.status_code == 200, res.text
    return res.json()


def zone_event(kind: str, when: float, dwell: float = 0) -> dict:
    return {"timestamp": when, "zone_id": "z", "event_type": kind, "dwell_time": dwell}


def test_saves_each_visit_and_crossing_once():
    camera = CameraHistory("cam1", ZONES)
    camera.add(FrameResult(zone_events=[zone_event("enter", 10)]), 10)
    camera.save()
    camera.add(
        FrameResult(
            zone_events=[zone_event("exit", 14, 4)],
            line_events=[{"timestamp": 15, "line_id": "l", "direction": "in"}],
        ),
        15,
    )
    camera.save()
    camera.save()
    assert query("SELECT * FROM visits") == [
        ("cam1", "z", 10, 4, None),
        ("cam1", "l", 15, None, "in"),
    ]


def test_today_is_counted_like_the_history():
    """Each visit and each direction, also after a restart, and again from zero on a new day."""
    noon = DAY.replace(hour=12).timestamp()
    add_visits(DAY - timedelta(seconds=1), 5, zone="z")
    add_visits(DAY, 2, zone="z")
    add_visits(DAY, 3, zone="l", direction="out")
    add_visits(DAY, 4, zone="deleted")
    camera = CameraHistory("cam1", ZONES)
    assert camera.today(noon) == {"z": 2, "l:in": 0, "l:out": 3}
    cross = {"timestamp": noon, "line_id": "l", "direction": "in"}
    enter, leave = zone_event("enter", noon), zone_event("exit", noon + 4, 4)
    camera.add(FrameResult(zone_events=[enter, enter], line_events=[cross]), noon)
    camera.add(FrameResult(zone_events=[leave, leave]), noon + 4)
    counts = {"z": 4, "l:in": 1, "l:out": 3}
    assert camera.today(noon + 5) == counts
    camera.save()
    assert CameraHistory("cam1", ZONES).today(noon) == counts

    # Who comes before midnight and leaves after it belongs to the first day.
    night = (DAY + timedelta(days=1)).timestamp()
    camera.add(FrameResult(zone_events=[zone_event("enter", night - 2)]), night - 2)
    assert camera.today(night - 1)["z"] == 5
    camera.add(FrameResult(zone_events=[zone_event("exit", night + 2, 4)]), night + 2)
    camera.save()
    assert set(camera.today(night + 3).values()) == {0}
    assert CameraHistory("cam1", ZONES).today(night - 1)["z"] == 5


def test_nothing_is_lost_when_saving_fails(monkeypatch):
    camera = CameraHistory("cam1", ZONES)
    camera.add(FrameResult(zone_events=[zone_event("exit", 14, 4)]), 14)
    with monkeypatch.context() as patch:
        patch.setattr(history, "connect", lambda: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            camera.save()
    camera.save()
    assert len(query("SELECT * FROM visits")) == 1


def test_time_without_the_camera(api):
    """It watches from 9:00 to 10:30, with a break of 15 minutes and a short one."""
    camera = CameraHistory("cam1", ZONES)
    day = datetime.combine(datetime.now().date() - timedelta(days=2), datetime.min.time())
    nine = day.replace(hour=9).timestamp()
    end = day + timedelta(days=1)
    for second in range(0, 5402, 2):
        if not 900 < second < 1800 and second not in (3000, 3002):
            camera.add(FrameResult(), nine + second)
    camera.save()
    period = {"start_time": day.isoformat(), "end_time": end.isoformat()}
    result = get(api, "peak-hours", camera_id="cam1", zone_id="z1", **period)
    missing = [h["missing"] for h in result["hours"][8:12]]
    assert missing == pytest.approx([1, 0.25, 0.5, 1], abs=0.005)
    assert result["missing"] == pytest.approx(1 - 1.25 / 24, abs=0.001)

    # Nobody comes: saved rarely, and at the end
    count = "SELECT sum(seconds) FROM watched"
    before = query(count)
    camera.add(FrameResult(), nine + 5402)
    camera.save()
    assert query(count) == before
    camera.save(last=True)
    assert query(count)[0][0] == pytest.approx(before[0][0] + 2)


def test_the_newest_minutes_are_not_missing(api):
    """They are not saved yet."""
    camera = CameraHistory("cam1", ZONES)
    now = time.time()
    for second in range(7200, 400, -2):
        camera.add(FrameResult(), now - second)
    camera.save()
    period = {"start_time": now - 7000, "end_time": now}
    period = {k: datetime.fromtimestamp(v).isoformat() for k, v in period.items()}
    assert get(api, "peak-hours", camera_id="cam1", zone_id="z1", **period)["missing"] == 0


def add_watched(day: datetime, hours: int = 24, camera="cam1"):
    first = int(day.timestamp() // 900)
    with connect() as conn:
        rows = [(camera, first + i, 900) for i in range(hours * 4)]
        conn.executemany("INSERT INTO watched VALUES (?, ?, ?)", rows)


@pytest.fixture
def usual_camera(api):
    """Counts of 20, 22, 18 and 24 in the past weeks, and a day off."""
    camera = api.post("/api/cameras", json={"name": "Cam", "url": "rtsp://x"}).json()["id"]
    with connect() as conn:
        conn.execute("UPDATE cameras SET counting_since = 0")
    yesterday = datetime.combine(datetime.now().date(), datetime.min.time()) - timedelta(days=1)
    for week, count in enumerate((20, 22, 0, 18, 24), 1):
        day = yesterday - timedelta(weeks=week)
        add_visits(day.replace(hour=8), count // 2, camera)
        add_visits(day.replace(hour=20), count // 2, camera)
        add_watched(day, 24 if count else 20, camera)
        add_visits(day.replace(hour=9), 50, camera, zone="z2")
    add_watched(yesterday, 24, camera)
    return camera, yesterday


def test_usual(api, usual_camera):
    camera, day = usual_camera

    def usual(day=day):
        params = {"camera_id": camera, "zone_id": "z1", "day": day.date().isoformat()}
        return api.get("/api/analytics/usual", params=params).json()

    result = usual()
    assert (result["weeks"], result["usual"], result["unusual"]) == (4, 21, "fewer")
    assert (result["hours"][8], result["hours"][9], result["until_hour"]) == (10.5, 0, 23)
    add_visits(day.replace(hour=12), 25, camera)
    assert usual()["unusual"] is None
    add_visits(day.replace(hour=12), 25, camera)
    assert usual()["unusual"] == "more"

    # Not enough days, and a day without the camera
    result = usual(day - timedelta(weeks=2))
    assert (result["complete"], result["weeks"], result["usual"]) == (True, 2, None)
    result = usual(day - timedelta(weeks=3))
    assert (result["complete"], result["usual"]) == (False, None)
    assert api.get("/api/analytics/usual?camera_id=x&zone_id=z1&day=2026-01-01").status_code == 404


def test_today_is_compared_up_to_this_time(api, usual_camera, monkeypatch):
    camera, yesterday = usual_camera

    class Noon(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromtimestamp(yesterday.replace(hour=20, minute=30).timestamp())

    monkeypatch.setattr("routers.analytics.datetime", Noon)
    for week in (1, 2, 4):
        add_visits((yesterday - timedelta(weeks=week)).replace(hour=20, minute=45), 50, camera)
        add_visits((yesterday - timedelta(weeks=week)).replace(hour=22), 7, camera)
    params = {"camera_id": camera, "zone_id": "z1", "day": yesterday.date().isoformat()}
    result = api.get("/api/analytics/usual", params=params).json()
    assert (result["usual"], result["until_hour"]) == (21, 20)
    assert (result["hours"][20], result["hours"][22]) == (10.5, 7)


def test_comparison_starts_again_when_counting_changes(api):
    zone = {"id": "z", "name": "Door", "points": [{"x": 0, "y": 0}, {"x": 1, "y": 1}]}
    body = {"name": "Cam", "url": "rtsp://x", "zones": [zone]}
    path = f"/api/cameras/{api.post('/api/cameras', json=body).json()['id']}"

    def since(**change) -> float:
        api.put(path, json=change)
        return query("SELECT counting_since FROM cameras")[0][0]

    first = since()
    assert since(name="New", zones=[{**zone, "name": "Gate", "max_objects": 3}]) == first
    moved = since(zones=[{**zone, "points": [{"x": 0, "y": 0}, {"x": 1, "y": 0.5}]}])
    assert since(small_objects=True) > moved > first
    assert since(fps=5) > moved


def test_checks_by_hand(api):
    line = {"id": "l", "type": "line", "points": [{"x": 0, "y": 0}, {"x": 1, "y": 1}]}
    body = {"name": "Cam", "url": "rtsp://x", "zones": [line]}
    camera = f"/api/cameras/{api.post('/api/cameras', json=body).json()['id']}"

    def save(count: str, by_hand: int, by_locus: int):
        check = {"count": count, "by_hand": by_hand, "by_locus": by_locus}
        return api.put(f"{camera}/checks", json=[check])

    assert save("l:in", 24, 22).status_code == 200
    (check,) = save("l:in", 50, 47).json()  # replaces the first one
    assert time.time() - check.pop("time") < 5
    assert check == {"count": "l:in", "by_hand": 50, "by_locus": 47}
    assert save("other", 1, 1).status_code == 409
    assert save("l:in", -1, 1).status_code == 422
    api.put(camera, json={"name": "New"})
    assert len(api.get(f"{camera}/checks").json()) == 1
    api.put(camera, json={"fps": 5})  # it counts in another way now
    assert api.get(f"{camera}/checks").json() == []
    api.delete(camera)
    assert query("SELECT * FROM checks") == []


def test_heatmap(api):
    camera = CameraHistory("cam1", ZONES)
    now = DAY.timestamp()
    for i, position in enumerate(((0, 0), (0.5, 0.5), (0.5, 0.5), (1, 1), (1.2, -0.1))):
        for part in (0, 0.3, 0.6):  # one point in a second, also with more pictures
            camera.add(FrameResult(positions=[position]), now + i + part)
        camera.save()  # adds to what is there
    camera.add(FrameResult(positions=[(0, 0)]), now + 90_000)
    camera.save()
    heatmap = get(api, "heatmap", camera_id="cam1")
    assert (heatmap["columns"], heatmap["rows"]) == (COLUMNS, ROWS) == (64, 36)
    assert [tuple(p.values()) for p in heatmap["points"]] == [
        (0, 0, 1),
        (63, 0, 1),
        (32, 18, 2),
        (63, 35, 1),
    ]
    assert get(api, "heatmap", camera_id="cam2")["points"] == []


def test_peak_hours(api):
    add_visits(DAY.replace(hour=14), 5, seconds=4)
    add_visits(DAY.replace(hour=9), 2)
    add_visits(DAY.replace(hour=9), 9, camera="cam2")
    add_visits(DAY.replace(hour=9), 9, zone="z2")
    result = get(api, "peak-hours", camera_id="cam1", zone_id="z1")
    assert (result["peak_hour"], result["peak_count"], result["total_events"]) == (14, 5, 7)
    assert [h["hour"] for h in result["hours"]] == list(range(24))
    assert result["hours"][14] == {
        "hour": 14,
        "count": 5,
        "avg_dwell": 4.0,
        "missing": 0,
    }
    add_visits(DAY.replace(hour=9), 3, zone="l", direction="in")
    add_visits(DAY.replace(hour=9), 4, zone="l", direction="out")
    line = {"camera_id": "cam1", "zone_id": "l"}
    assert get(api, "peak-hours", **line, direction="in")["total_events"] == 3
    assert [r["visits"] for r in get(api, "export", **line, direction="out")["data"]] == [4]
    assert get(api, "peak-hours", camera_id="other", zone_id="z1")["total_events"] == 0


def test_export(api):
    zones = [{"id": "z1", "name": "Front door", "points": []}]
    api.post("/api/cameras", json={"name": "Cam", "url": "rtsp://x", "zones": zones})
    add_visits(DAY.replace(hour=14, minute=59), 3)
    add_visits(DAY.replace(hour=14), 2, zone="line", seconds=None, direction="out")
    line, zone = get(api, "export")["data"]
    assert zone == {
        "bucket": "2026-03-01T14:00:00",
        "camera_id": "cam1",
        "zone_id": "z1",
        "zone": "Front door",
        "direction": None,
        "visits": 3,
        "avg_dwell_time": 5.0,
    }
    assert (line["zone"], line["direction"], line["visits"]) == ("line", "out", 2)
    assert line["avg_dwell_time"] is None

    params = {"start_time": DAY.isoformat(), "end_time": (DAY + timedelta(days=1)).isoformat()}
    text = api.get("/api/analytics/export", params={**params, "format": "csv"}).text
    assert text.splitlines()[2] == "2026-03-01T14:00:00,cam1,z1,Front door,,3,5.0"


def test_times_with_a_time_zone(api):
    add_visits(datetime.now() - timedelta(minutes=5), 1)
    utc = datetime.now(timezone.utc)
    period = {"start_time": utc - timedelta(minutes=10), "end_time": utc}
    period = {k: v.isoformat().replace("+00:00", "Z") for k, v in period.items()}
    assert get(api, "peak-hours", camera_id="cam1", zone_id="z1", **period)["total_events"] == 1


def test_old_history_is_deleted():
    now = time.time()
    with connect() as conn:
        for days in (89, 91):
            when = now - days * 86400
            conn.execute("INSERT INTO visits VALUES ('cam', 'z', ?, 1, NULL)", (when,))
            conn.execute("INSERT INTO heatmap VALUES ('cam', ?, 1, 1)", (when // 3600,))
        for camera, count in (("cam", history.MAX_EVENTS + 5), ("quiet", 3)):
            conn.executemany(
                "INSERT INTO livestream_events (camera_id, type, message, timestamp) "
                "VALUES (?, 'zone', ?, 1)",
                [(camera, str(i)) for i in range(count)],
            )
    history.delete_old()
    assert query(
        "SELECT camera_id, count(*), min(CAST(message AS INTEGER)) "
        "FROM livestream_events GROUP BY camera_id"
    ) == [("cam", history.MAX_EVENTS, 5), ("quiet", 3, 0)]
    assert query("SELECT count(*) FROM visits") == query("SELECT count(*) FROM heatmap") == [(1,)]
