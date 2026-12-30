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
        found = dict(tracker.update(np.array(boxes)))
        right = 1 if i % 2 else 0
        if i == 0:
            first, second = found[1 - right], found[right]
        assert found == {1 - right: first, right: second}
    assert tracker.ids() == {first, second}


def test_weak_boxes_continue_a_track_but_do_not_start_one():
    tracker = ByteTrack(threshold=0.5)
    assert tracker.update(np.array([box(0, conf=0.3)])) == []
    tracker.update(np.array([box(0)]))
    ((_, track_id),) = tracker.update(np.array([box(0)]))
    assert tracker.update(np.array([box(2, conf=0.3)])) == [(0, track_id)]


def test_lost_objects_keep_their_id_for_a_while():
    tracker = ByteTrack(max_lost=10)
    nothing = np.empty((0, 6))
    for _ in range(5):
        ((_, track_id),) = tracker.update(np.array([box(50)]))
    for _ in range(5):
        assert tracker.update(nothing) == []
    assert tracker.update(np.array([box(50)])) == [(0, track_id)]
    for _ in range(11):
        tracker.update(nothing)
    assert tracker.ids() == set()


def test_unusable_boxes_are_ignored():
    tracker = ByteTrack()
    bad = [[np.nan, 0, 10, 10, 0.9, 0], [10, 10, 10, 50, 0.9, 0], [50, 50, 20, 20, 0.9, 0]]
    assert tracker.update(np.array(bad)) == []
