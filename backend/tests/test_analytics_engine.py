import numpy as np
import pytest
from conftest import make_model

from config import settings
from services.analytics_engine import AnalyticsEngine, crossing_direction

SIZE = 200  # frames are 200 x 200
SQUARE = [{"x": 0.4, "y": 0.0}, {"x": 0.6, "y": 0.0}, {"x": 0.6, "y": 1.0}, {"x": 0.4, "y": 1.0}]
LINE = [{"x": 0.5, "y": 1.0}, {"x": 0.5, "y": 0.0}]


@pytest.fixture
def engine():
    """Makes engines where the test decides what the detector finds."""
    make_model(
        settings.models_dir / "fake.onnx", classes=3, names="{0: 'person', 1: 'car', 2: 'truck'}"
    )
    return lambda zones=None, classes=None: Walk(AnalyticsEngine("fake", zones, classes))


class Walk:
    def __init__(self, engine: AnalyticsEngine):
        self.engine = engine
        self.time = 0.0
        self.motion = True
        engine._has_motion = lambda frame: self.motion

    def see(self, *objects, dt=1.0, wall=None, width=40):
        """One frame. Objects are (center x, class, optional confidence)."""
        rows = [
            [x - width / 2, 60, x + width / 2, 140, score[0] if score else 0.9, c]
            for x, c, *score in objects
        ]
        self.engine.detector = Found(self.engine.detector.names, rows)
        self.time += dt
        frame = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
        return self.engine.process_frame(
            frame, self.time if wall is None else wall, clock=self.time
        )


class Found:
    def __init__(self, names, rows):
        self.names, self.rows = names, rows

    def detect(self, frame, conf, classes):
        rows = [r for r in self.rows if r[4] >= conf and (not classes or r[5] in classes)]
        return np.array(rows, dtype=float).reshape(-1, 6)


def test_without_zones_every_object_counts_once(engine):
    walk = engine()
    for x in range(40, 100, 10):
        result = walk.see((x, 1), (x + 60, 0))
    assert result.total_count == 2
    assert [b["label"] for b in result.boxes] == ["car", "person"]


def test_zone_visit_has_one_enter_and_one_exit(engine):
    walk = engine([{"id": "z", "name": "Door", "points": SQUARE}])
    events = []
    for x in range(40, 180, 10):
        events += walk.see((x, 1)).zone_events
    assert [e["event_type"] for e in events] == ["enter", "exit"]
    enter, leave = events
    assert leave["zone"] == "Door" and leave["label"] == "car"
    assert leave["dwell_time"] == leave["timestamp"] - enter["timestamp"] == 4
    assert walk.engine.zone_counts == {"z": 1} and walk.engine.total_count == 1


def test_nothing_new_happens_without_motion(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    assert len(walk.see((100, 1)).zone_events) == 1
    walk.motion = False
    result = walk.see(dt=0.5)
    assert result.zone_events == [] and result.track_events == []
    assert result.boxes[0]["dwell_time"] == 0.5
    assert result.zone_counts == {"z": 1}


def test_an_object_that_disappears_leaves_its_zone(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    for _ in range(4):
        walk.see((100, 1))
    events = [e for _ in range(40) for e in walk.see().zone_events]
    assert [(e["event_type"], e["dwell_time"], e["timestamp"]) for e in events] == [("exit", 3, 4)]


def test_finish_closes_open_visits(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    walk.see((100, 1))
    walk.see((100, 1))
    assert [e["event_type"] for e in walk.engine.finish().zone_events] == ["exit"]
    assert walk.engine.finish().zone_events == []


def test_line_direction_and_wrong_way(engine):
    walk = engine([{"id": "l", "name": "Gate", "type": "line", "points": LINE, "direction": "in"}])
    events = []
    for x in [*range(60, 150, 10), *range(130, 60, -10)]:
        result = walk.see((x, 1))
        events += result.line_events
    assert [(e["direction"], e["wrong_way"]) for e in events] == [("in", False), ("out", True)]
    assert result.zone_counts == {"l": 1}  # one object


@pytest.mark.parametrize(
    "start,end,expected",
    [
        ((0, 5), (10, 5), "in"),
        ((10, 5), (0, 5), "out"),
        ((0, 5), (4, 5), None),
        ((0, 50), (10, 50), None),
    ],
)
def test_crossing_direction(start, end, expected):
    """The line goes up from (5, 10) to (5, 0)."""
    assert crossing_direction(start, end, (5, 10), (5, 0)) == expected


def test_class_filters(engine):
    walk = engine([{"id": "z", "points": SQUARE, "classes": ["car"]}])
    result = walk.see((100, 0), (100, 1))
    assert [e["label"] for e in result.zone_events] == ["car"]
    assert walk.engine._wanted_classes() == {1}
    assert [b["label"] for b in engine(classes=["person"]).see((50, 0), (150, 1)).boxes] == [
        "person"
    ]


def test_positions_are_relative_to_the_frame(engine):
    event = engine().see((50, 1)).track_events[0]
    assert (event["x"], event["y"]) == (0.25, 0.5)


def test_unfinished_zones_are_skipped(engine):
    zones = [{"id": "a", "points": SQUARE[:2]}, {"id": "b", "type": "line", "points": LINE[:1]}]
    assert engine(zones).engine.zones == []


def test_draw_annotations(engine):
    walk = engine(
        [
            {"id": "z", "points": SQUARE, "color": "#ff0000"},
            {"id": "l", "type": "line", "points": LINE},
        ]
    )
    result = walk.see((100, 1))
    frame = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    walk.engine.draw_annotations(frame, result)
    assert frame.any()


def test_real_motion_check(engine):
    engine = AnalyticsEngine("fake")
    still = np.zeros((480, 640, 3), dtype=np.uint8)
    moved = still.copy()
    moved[100:300, 100:300] = 255
    for _ in range(3):
        engine._has_motion(still)
    assert not engine._has_motion(still)
    assert engine._has_motion(moved)


def test_weak_detections_continue_only_confirmed_objects(engine):
    walk = engine()
    assert walk.see((30, 1, 0.18), dt=0.1).boxes == []
    assert walk.see((100, 1), dt=0.1).boxes == []
    (box,) = walk.see((100, 1), dt=0.1).boxes
    result = walk.see((103, 1, 0.18), (30, 1, 0.18), dt=0.1)
    assert [(b["id"], b["conf"]) for b in result.boxes] == [(box["id"], 0.18)]
    assert result.total_count == 1


def test_small_fast_object_crosses_a_line_on_confirmation(engine):
    walk = engine([{"id": "l", "type": "line", "points": LINE}])
    walk.see(dt=0.13)
    assert walk.see((92, 1, 0.95), dt=0.13, width=14).boxes == []
    result = walk.see((108, 1, 0.95), dt=0.13, width=14)
    assert [e["direction"] for e in result.line_events] == ["in"]
    assert result.total_count == 1


def test_boundary_jitter_does_not_repeat_a_crossing_or_visit(engine):
    zone = [{"x": 0.5, "y": 0}, {"x": 0.8, "y": 0}, {"x": 0.8, "y": 1}, {"x": 0.5, "y": 1}]
    walk = engine([{"id": "l", "type": "line", "points": LINE}, {"id": "z", "points": zone}])
    frames = [walk.see((x, 1), dt=0.1) for x in [90, 96, 99, 101, 99, 101, 106, 110]]
    assert [e["direction"] for f in frames for e in f.line_events] == ["in"]
    assert [e["event_type"] for f in frames for e in f.zone_events] == ["enter"]
    leave = walk.see((92, 1), dt=0.1)
    assert [e["direction"] for e in leave.line_events] == ["out"]
    assert [e["event_type"] for e in leave.zone_events] == ["exit"]


def test_label_flicker_keeps_a_filtered_vehicle_visible(engine):
    walk = engine([{"id": "z", "points": SQUARE, "classes": ["car"]}], classes=["car"])
    results = [walk.see((100, c), dt=0.1) for c in (1, 1, 2, 1, 2, 2, 1)]
    assert [r.boxes[0]["label"] for r in results] == ["car"] * len(results)
    assert len({r.boxes[0]["id"] for r in results}) == 1
    assert [e["event_type"] for r in results for e in r.zone_events] == ["enter"]
    results = [walk.see((100, 2), dt=0.1) for _ in range(3)]
    assert results[-1].boxes == []
    assert [e["event_type"] for e in results[-1].zone_events] == ["exit"]


def test_still_picture_is_checked_again_and_exit_uses_last_detection(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    walk.see((100, 1), dt=0.1)
    walk.motion = False
    assert walk.see((100, 1), dt=0.2).boxes
    assert walk.see(dt=0.5).boxes
    assert not walk.see(dt=0.4).boxes
    events = [e for _ in range(10) for e in walk.see(dt=0.2).zone_events]
    (leave,) = events
    assert leave["timestamp"] == pytest.approx(0.3)
    assert leave["dwell_time"] == pytest.approx(0.2)


def test_camera_clock_jump_does_not_change_a_visit_or_track_id(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    start = walk.see((100, 1), dt=0.1, wall=123456789)
    inside = walk.see((100, 1), dt=0.3, wall=100)
    assert inside.boxes[0]["id"] == start.boxes[0]["id"]
    assert inside.boxes[0]["dwell_time"] == pytest.approx(0.3)
    assert inside.zone_events == []
    assert inside.track_events[0]["timestamp"] == 100


def test_how_many_are_in_a_zone_now(engine):
    walk = engine([{"id": "z", "points": SQUARE}, {"id": "l", "type": "line", "points": LINE}])
    assert walk.see(dt=0.1).zone_now == {"z": 0}
    for _ in range(2):
        result = walk.see((90, 0), (120, 1), dt=0.1)
    assert result.zone_now == {"z": 2}
    # A short miss does not change it, and it goes down without an exit in the picture.
    assert walk.see((90, 0), dt=0.1).zone_now == {"z": 2}
    for _ in range(15):
        result = walk.see((90, 0), dt=0.1)
    assert result.zone_now == {"z": 1} and result.zone_counts["z"] == 2
