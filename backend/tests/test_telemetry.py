"""Saved events: DuckDB, the archive and the analytics API."""

from datetime import datetime, timedelta, timezone

import duckdb

from config import settings
from services.analytics_engine import FrameResult
from services.archiver import Archiver
from services.telemetry import Telemetry, TelemetryBuffer, telemetry

DAY = datetime(2026, 3, 1)


def visits(time: datetime, count: int, camera: str = "cam1", dwell: float = 5.0) -> None:
    rows = []
    for i in range(count):
        rows.append((time, camera, "z1", "enter", i, 0.0))
        rows.append((time + timedelta(seconds=dwell), camera, "z1", "exit", i, dwell))
    telemetry.insert("zone_events", rows)


def query(api, name: str, **params) -> dict:
    period = {"start_time": DAY.isoformat(), "end_time": (DAY + timedelta(days=1)).isoformat()}
    res = api.get(f"/api/analytics/{name}", params={**period, **params})
    assert res.status_code == 200, res.text
    return res.json()


def test_buffer_writes_all_events():
    buffer = TelemetryBuffer("cam1")
    buffer.add(
        FrameResult(
            zone_events=[
                {
                    "timestamp": 1.0,
                    "zone_id": "z",
                    "event_type": "enter",
                    "track_id": 1,
                    "dwell_time": 0.0,
                }
            ],
            line_events=[{"timestamp": 2.0, "line_id": "l", "direction": "in", "track_id": 1}],
            track_events=[{"timestamp": 3.0, "track_id": 1, "class_id": 2, "x": 0.5, "y": 0.5}],
        )
    )
    buffer.flush()
    buffer.flush()  # nothing is written twice
    time = datetime.fromtimestamp
    assert telemetry.query("FROM zone_events") == [(time(1), "cam1", "z", "enter", 1, 0.0)]
    assert telemetry.query("FROM line_events") == [(time(2), "cam1", "l", "in", 1)]
    assert telemetry.query("FROM object_tracks") == [(time(3), "cam1", 1, 2, 0.5, 0.5)]


def test_positions_are_saved_every_two_seconds():
    buffer = TelemetryBuffer("cam1")
    for i in range(50):  # 5 seconds, 2 objects
        events = [
            {"timestamp": 10 + i / 10, "track_id": t, "class_id": 0, "x": 0, "y": 0} for t in (1, 2)
        ]
        buffer.add(FrameResult(track_events=events))
        if i == 25:
            buffer.flush()
    buffer.flush()
    assert telemetry.query(
        "SELECT track_id, count(*) FROM object_tracks GROUP BY 1 ORDER BY 1"
    ) == [(1, 3), (2, 3)]


def test_damaged_file_is_replaced(tmp_path):
    path = tmp_path / "t.duckdb"
    path.write_bytes(b"damaged" * 5000)
    store = Telemetry(path)
    assert store.query("SELECT count(*) FROM zone_events") == [(0,)]
    store.close()
    assert len(list(tmp_path.glob("t-broken-*.duckdb"))) == 1


def test_peak_hours(api):
    visits(DAY.replace(hour=14), 5, dwell=4)
    visits(DAY.replace(hour=9), 2)
    visits(DAY.replace(hour=9), 9, camera="cam2")
    result = query(api, "peak-hours", camera_id="cam1")
    assert (result["peak_hour"], result["peak_count"], result["total_events"]) == (14, 5, 7)
    assert [h["hour"] for h in result["hours"]] == list(range(24))
    assert result["hours"][14] == {"hour": 14, "count": 5, "avg_dwell": 4.0}
    assert query(api, "peak-hours", camera_id="other")["total_events"] == 0


def test_export(api):
    zones = '[{"id": "z1", "name": "Front door"}]'
    api.post("/api/cameras", json={"id": "cam1", "name": "Cam", "url": "rtsp://x", "zones": zones})
    visits(DAY.replace(hour=14), 3)
    assert query(api, "export")["data"] == [
        {
            "bucket": "2026-03-01T14:00:00",
            "camera_id": "cam1",
            "zone_id": "z1",
            "zone": "Front door",
            "visits": 3,
            "avg_dwell_time": 5.0,
        }
    ]
    period = {"start_time": DAY.isoformat(), "end_time": (DAY + timedelta(days=1)).isoformat()}
    text = api.get("/api/analytics/export", params={**period, "format": "csv"}).text
    assert text.splitlines()[1] == "2026-03-01T14:00:00,cam1,z1,Front door,3,5.0"


def test_times_with_a_time_zone(api):
    now = datetime.now()
    visits(now - timedelta(minutes=5), 1)
    utc = datetime.now(timezone.utc)
    period = {"start_time": utc - timedelta(minutes=10), "end_time": utc}
    period = {k: v.isoformat().replace("+00:00", "Z") for k, v in period.items()}
    assert query(api, "peak-hours", **period)["total_events"] == 1


def test_heatmap(api):
    rows = [
        (DAY, "cam1", 1, 0, 0.25, 0.5),
        (DAY, "cam1", 1, 0, 640.0, 300.0),
        (DAY, "cam2", 1, 0, 0.1, 0.1),
    ]
    telemetry.insert("object_tracks", rows)
    assert query(api, "heatmap", camera_id="cam1") == {"points": [{"x": 0.25, "y": 0.5}]}


def test_archive_keeps_every_row():
    """Two runs in one month must not overwrite each other."""
    archiver = Archiver(retention_days=30)
    old, new = datetime.now() - timedelta(days=60), datetime.now()
    visits(new, 1)
    for camera in ("first", "second"):
        visits(old, 2, camera)
        archiver.run()

    files = list(settings.archives_dir.glob("zone_events_*.parquet"))
    assert len(files) == 2
    saved = duckdb.sql(
        f"SELECT camera_id, count(*) FROM '{settings.archives_dir}/*.parquet' GROUP BY 1"
    )
    assert sorted(saved.fetchall()) == [("first", 4), ("second", 4)]
    assert telemetry.query("SELECT DISTINCT camera_id FROM zone_events") == [("cam1",)]

    archiver.run()
    assert len(list(settings.archives_dir.iterdir())) == 2  # no empty files


def test_archive_deletes_nothing_when_writing_fails(monkeypatch):
    visits(datetime.now() - timedelta(days=60), 2)
    monkeypatch.setattr(settings, "data_dir", settings.data_dir / "missing")
    Archiver(retention_days=30).run()
    assert telemetry.query("SELECT count(*) FROM zone_events") == [(4,)]
