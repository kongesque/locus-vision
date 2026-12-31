import numpy as np
import pytest
from conftest import make_model

from config import settings
from services.analytics_engine import (
    STILL_SECONDS,
    WAIT_SECONDS,
    AnalyticsEngine,
    crossing_direction,
)
from services.onnx_detector import letterbox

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
        self.motion = True  # everything changes from picture to picture
        self.gray = 0

    def see(self, *objects, dt=1.0, wall=None, width=40):
        """One frame. Objects are (center x, class, optional confidence)."""
        rows = [
            [x - width / 2, 60, x + width / 2, 140, score[0] if score else 0.9, c]
            for x, c, *score in objects
        ]
        self.engine.detector = Found(self.engine.detector.names, rows)
        self.time += dt
        self.gray = 255 - self.gray if self.motion else self.gray
        frame = np.full((SIZE, SIZE, 3), self.gray, dtype=np.uint8)
        return self.engine.process_frame(
            frame, self.time if wall is None else wall, clock=self.time
        )


class Found:
    """A detector for pictures of the size of the frames. Finds what is inside the areas."""

    input_w = input_h = 224
    any_size = True

    def __init__(self, names, rows):
        self.names, self.rows = names, rows
        self.areas = []  # of the last look

    def fit(self, frame, small_objects):
        return letterbox(frame, self.input_w, self.input_h)

    def look(self, picture, areas, conf, classes):
        self.areas = areas
        scale = self.input_w / SIZE
        rows = [
            [*(scale * n for n in box), score, c]
            for *box, score, c in self.rows
            if score >= conf and (not classes or c in classes)
        ]
        inside = [
            any(r[0] >= a[0] and r[1] >= a[1] and r[2] <= a[2] and r[3] <= a[3] for a in areas)
            for r in rows
        ]
        return np.array(rows, dtype=float).reshape(-1, 6)[np.array(inside, dtype=bool)]


def test_without_zones_the_picture_is_one_area(engine):
    walk = engine()
    events = []
    for x in range(20, 100, 10):  # one of them comes from the edge
        result = walk.see((x, 1), (x + 60, 0))
        events += result.zone_events
    assert [(e["zone_id"], e["event_type"]) for e in events] == [("view", "enter")] * 2
    assert [b["label"] for b in result.boxes] == ["car", "person"]
    assert result.zone_now == {"view": 2}


def test_zone_visit_has_one_enter_and_one_exit(engine):
    walk = engine([{"id": "z", "name": "Door", "points": SQUARE}])
    events = []
    for x in range(40, 180, 10):
        events += walk.see((x, 1)).zone_events
    assert [e["event_type"] for e in events] == ["enter", "exit"]
    enter, leave = events
    assert leave["zone"] == "Door" and leave["label"] == "car"
    assert leave["dwell_time"] == leave["timestamp"] - enter["timestamp"] == 4


def test_nothing_new_happens_without_motion(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    assert len(walk.see((100, 1)).zone_events) == 1
    walk.motion = False
    result = walk.see(dt=0.5)
    assert result.zone_events == [] and result.line_events == []
    assert result.boxes[0]["dwell_time"] == 0.5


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
        events += walk.see((x, 1)).line_events
    assert [(e["direction"], e["wrong_way"]) for e in events] == [("in", False), ("out", True)]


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
    assert engine().see((50, 1)).positions == [(0.25, 0.5)]


def test_unfinished_zones_are_skipped(engine):
    zones = [{"id": "a", "points": SQUARE[:2]}, {"id": "b", "type": "line", "points": LINE[:1]}]
    assert engine(zones).engine.zones == []


def test_weak_detections_continue_only_confirmed_objects(engine):
    walk = engine()
    assert walk.see((30, 1, 0.18), dt=0.1).boxes == []
    assert walk.see((100, 1), dt=0.1).boxes == []
    (box,) = walk.see((100, 1), dt=0.1).boxes
    result = walk.see((103, 1, 0.18), (30, 1, 0.18), dt=0.1)
    assert [(b["id"], b["conf"]) for b in result.boxes] == [(box["id"], 0.18)]


def test_small_fast_object_crosses_a_line_on_confirmation(engine):
    walk = engine([{"id": "l", "type": "line", "points": LINE}])
    walk.see(dt=0.13)
    assert walk.see((92, 1, 0.95), dt=0.13, width=14).boxes == []
    result = walk.see((108, 1, 0.95), dt=0.13, width=14)
    assert [e["direction"] for e in result.line_events] == ["in"]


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


def test_still_picture_is_checked_again_and_exit_uses_the_last_time_it_was_there(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    for _ in range(3):
        walk.see((100, 1), dt=0.1)
    walk.motion = False
    assert walk.see(dt=0.2).boxes  # nothing changed, so it is still there
    walk.see((100, 1), dt=0.8)
    assert walk.see(dt=STILL_SECONDS - 0.2).boxes
    events = [e for _ in range(12) for e in walk.see(dt=0.2).zone_events]
    (leave,) = events
    assert leave["dwell_time"] == pytest.approx(0.2 + 0.2 + 0.8 + STILL_SECONDS - 0.2)


def test_only_the_changed_part_is_analysed_and_the_rest_stays(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    walk.engine.detector = detector = Found(walk.engine.detector.names, [])
    frame = np.zeros((224, 224, 3), dtype=np.uint8)
    still, moving = [150, 150, 230, 230, 0.9, 0], [10, 10, 30, 40, 0.9, 0]
    half = [150, 150, 157, 200, 0.8, 0]  # what is left of the still one at the edge of an area
    results = []
    for i in range(12):
        moving = [10 + i, 10, 30 + i, 40, 0.9, 0]
        detector.look = lambda *_, i=i, m=moving: np.array([m, half if i else still], float)
        moved = frame.copy()
        moved[10:40, 10 + i : 30 + i] = 200
        walk.engine._last_whole = 0.1 * i  # not yet time for the whole picture
        results.append(walk.engine.process_frame(moved, 0.1 * i))
    assert {b["id"] for r in results for b in r.boxes} == {1, 2}
    assert not any(b["is_counted"] for b in results[-1].boxes)  # in no zone
    assert all(r.boxes[1]["w"] > 60 for r in results[1:])


def test_a_lost_object_is_looked_for_where_it_was(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    for _ in range(2):
        walk.see((100, 1), dt=0.1)
    walk.see(dt=0.1)  # the detector missed it
    walk.motion = False
    assert walk.engine.wait == 0
    assert walk.see((100, 1), dt=0.1).boxes[0]["id"] == 1
    x1, y1, x2, y2 = walk.engine.detector.areas[0]
    assert (x2 - x1) * (y2 - y1) < 224 * 224


def test_boxes_follow_their_objects_between_two_looks(engine):
    walk = engine()
    for x in (50, 60, 70):
        result = walk.see((x, 1), dt=0.1)
    (box,) = result.at(walk.time + 0.05).boxes
    assert box["x"] == pytest.approx(70 + 5 - 20, abs=1)


def test_slow_objects_need_fewer_looks(engine):
    slow, fast = engine(), engine()
    for i in range(5):
        slow.see((50 + i, 1), dt=0.1)
        fast.see((50 + 20 * i, 1), dt=0.1)
    assert slow.engine.wait == WAIT_SECONDS
    assert 0 < fast.engine.wait < WAIT_SECONDS


def test_camera_clock_jump_does_not_change_a_visit_or_track_id(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    start = walk.see((100, 1), dt=0.1, wall=123456789)
    inside = walk.see((100, 1), dt=0.3, wall=100)
    assert inside.boxes[0]["id"] == start.boxes[0]["id"]
    assert inside.boxes[0]["dwell_time"] == pytest.approx(0.3)
    assert inside.zone_events == []
    assert walk.engine.finish().zone_events[0]["timestamp"] == 100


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
    assert result.zone_now == {"z": 1}


def test_somebody_who_appears_inside_a_zone_for_a_moment_does_not_count(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    walk.see(dt=0.1)
    events = [e for _ in range(3) for e in walk.see((100, 1), dt=0.07).zone_events]
    events += [e for _ in range(20) for e in walk.see(dt=0.1).zone_events]
    assert events == []


def test_somebody_who_appears_inside_a_zone_and_stays_counts(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    walk.see(dt=0.1)
    walk.see((100, 1), dt=0.1)
    assert walk.see((100, 1), dt=0.1).zone_events == []
    started = walk.time
    assert walk.see((100, 1), dt=0.1).zone_events == []
    (enter,) = walk.see((100, 1), dt=0.1).zone_events
    assert (enter["event_type"], enter["timestamp"]) == ("enter", started)
    walk.see((115, 1), dt=0.1)
    (leave,) = walk.see((130, 1), dt=0.1).zone_events
    assert leave["event_type"] == "exit"
    assert leave["dwell_time"] == pytest.approx(walk.time - started)


def test_a_slow_camera_counts_at_the_second_look(engine):
    walk = engine([{"id": "z", "points": SQUARE}])
    walk.see(dt=0.7)
    walk.see((100, 1), dt=0.7)
    assert [e["event_type"] for e in walk.see((100, 1), dt=0.7).zone_events] == ["enter"]
