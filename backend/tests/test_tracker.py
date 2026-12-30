import itertools

import numpy as np

from services.tracker import ByteTrack, _assign


def box(x: float, y: float = 100, conf: float = 0.9) -> list[float]:
    return [x, y, x + 40, y + 80, conf, 0]


def test_assign_finds_the_cheapest_pairs():
    rng = np.random.default_rng(1)
    for rows, cols in itertools.product(range(1, 5), repeat=2):
        cost = rng.random((rows, cols))
        pairs = _assign(cost)
        assert len(pairs) == min(rows, cols)
        small, large = sorted((rows, cols))
        square = cost if rows <= cols else cost.T
        best = min(
            sum(square[i, p[i]] for i in range(small))
            for p in itertools.permutations(range(large), small)
        )
        assert np.isclose(sum(cost[r, c] for r, c in pairs), best)


def test_ids_stay_with_moving_objects():
    tracker = ByteTrack()
    for i in range(20):
        # The order of the boxes changes in every frame.
        boxes = [box(i * 5), box(600 - i * 5, 300)][:: 1 if i % 2 else -1]
        found = dict(tracker.update(np.array(boxes), i / 15))
        right = 1 if i % 2 else 0
        if i == 0:
            first, second = found[1 - right], found[right]
        assert found == {1 - right: first, right: second}
    assert tracker.ids() == {first, second}


def test_weak_boxes_continue_a_track_but_do_not_start_one():
    tracker = ByteTrack(threshold=0.5)
    assert tracker.update(np.array([box(0, conf=0.3)]), 0.0) == []
    tracker.update(np.array([box(0)]), 0.1)
    ((_, track_id),) = tracker.update(np.array([box(0)]), 0.2)
    assert tracker.update(np.array([box(2, conf=0.3)]), 0.3) == [(0, track_id)]


def test_lost_objects_keep_their_id_for_a_while():
    tracker = ByteTrack()
    nothing = np.empty((0, 6))
    detection = np.array([box(50)])
    ((_, track_id),) = tracker.update(detection, 0.0)
    for frame in range(1, 26):
        assert tracker.update(nothing, frame / 25) == []
    assert tracker.update(detection, 1.1) == [(0, track_id)]
    assert tracker.update(nothing, 2.4) == []
    assert tracker.ids() == set()


def test_fast_object_without_overlap_starts_and_keeps_one_id():
    tracker = ByteTrack()
    tracker.update(np.empty((0, 6)), 0.0)
    for i, t in enumerate((0.13, 0.26, 0.39, 0.64)):
        x = round(125 * t)
        found = tracker.update(np.array([[x, 0, x + 14, 36, 0.95, 0]]), t)
        assert found == ([] if i == 0 else [(0, 1)])


def test_prediction_uses_elapsed_time_when_a_moving_object_reappears():
    tracker = ByteTrack()
    for t in (0.0, 0.1, 0.2, 0.3):
        ((_, track_id),) = tracker.update(np.array([box(t * 140)]), t)
    assert tracker.update(np.empty((0, 6)), 0.39) == []
    assert tracker.update(np.array([box(0.7 * 140)]), 0.7) == [(0, track_id)]


def test_unusable_boxes_are_ignored():
    tracker = ByteTrack()
    bad = [[np.nan, 0, 10, 10, 0.9, 0], [10, 10, 10, 50, 0.9, 0], [50, 50, 20, 20, 0.9, 0]]
    assert tracker.update(np.array(bad), 0.0) == []
