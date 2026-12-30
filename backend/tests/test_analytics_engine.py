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
    make_model(settings.models_dir / "fake.onnx", names="{0: 'person', 1: 'car'}")
    return lambda zones=None, classes=None: Walk(AnalyticsEngine("fake", zones, classes))


class Walk:
    def __init__(self, engine: AnalyticsEngine):
        self.engine = engine
        self.time = 0.0
        self.motion = True
        engine._has_motion = lambda frame: self.motion

    def see(self, *objects):
        """One frame. Objects are (center x, class)."""
        rows = [[x - 20, 60, x + 20, 140, 0.9, c] for x, c in objects]
        self.engine.detector = Found(self.engine.detector.names, rows)
        self.time += 1
        frame = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
        return self.engine.process_frame(frame, self.time)


class Found:
    def __init__(self, names, rows):
        self.names, self.rows = names, rows

    def detect(self, frame, conf, classes):
        rows = [r for r in self.rows if not classes or r[5] in classes]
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
    assert leave["dwell_time"] == leave["timestamp"] - enter["timestamp"] == 5
    assert walk.engine.zone_counts == {"z": 1} and walk.engine.total_count == 1


def test_nothing_new_happens_without_motion(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    assert len(walk.see((100, 1)).zone_events) == 1
    walk.motion = False
    result = walk.see()
    assert result.zone_events == [] and result.track_events == []
    assert result.boxes[0]["dwell_time"] == 1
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
    events, alerts = [], []
    for x in [*range(60, 150, 10), *range(130, 60, -10)]:
        result = walk.see((x, 1))
        events += result.line_events
        alerts += result.alerts
    assert [e["direction"] for e in events] == ["in", "out"]
    assert [a["message"] for a in alerts] == ["car crossed Gate the wrong way"]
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
    assert walk.engine._wanted_classes() == [1]
    assert [b["label"] for b in engine(classes=["person"]).see((50, 0), (150, 1)).boxes] == [
        "person"
    ]


def test_positions_are_relative_to_the_frame(engine):
    event = engine().see((50, 1)).track_events[0]
    assert (event["x"], event["y"], event["class_id"]) == (0.25, 0.5, 1)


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
