"""
ByteTrack multi-object tracking (Zhang et al., 2021, https://arxiv.org/abs/2110.06864).

Adapted from ByteTrack in supervision 0.30 (MIT, Copyright (c) 2022
Roboflow), which was removed in supervision 0.31. Only needs NumPy.
"""

import numpy as np

LOST_SECONDS = 1.2
COAST_SECONDS = 0.4
BUFFER = 0.65
MATCH_LIMIT = 0.79
LOST_MATCH_LIMIT = 0.5
FAST = 0.5  # an object is fast when it moves by this part of its size between two looks
REACH = 6.0  # a new object may move this many times its size per second
REACH_LIMIT = 1.5
TOO_FAR = 0.7  # times its size. Objects that move this far between two looks get lost


class _Track:
    def __init__(self, box: np.ndarray, now: float):
        self.id: int | None = None
        self.lost = False
        self.box = box
        self.row: np.ndarray | None = None  # the last detection of a confirmed object
        self.seen = now
        self.vx = self.vy = 0.0

    @property
    def size(self) -> float:
        x1, y1, x2, y2 = self.box
        return ((x2 - x1) * (y2 - y1)) ** 0.5

    def is_fast(self, now: float) -> bool:
        moved = np.hypot(self.vx, self.vy) * min(now - self.seen, COAST_SECONDS)
        return moved >= FAST * self.size

    def predict(self, now: float) -> tuple[float, float, float, float]:
        dt = min(now - self.seen, COAST_SECONDS)
        dx, dy = self.vx * dt, self.vy * dt
        x1, y1, x2, y2 = self.box
        return x1 + dx, y1 + dy, x2 + dx, y2 + dy

    def update(self, box: np.ndarray, now: float) -> None:
        dt = now - self.seen
        if dt > 0:
            x1, y1, x2, y2 = box - self.box
            weight = min(dt / 0.15, 1.0) if self.id is not None else 1.0
            self.vx += weight * ((x1 + x2) / (2 * dt) - self.vx)
            self.vy += weight * ((y1 + y2) / (2 * dt) - self.vy)
        self.box = box
        self.seen = now
        self.lost = False


def _overlap(a: np.ndarray, b: np.ndarray, buffer: float = 0) -> np.ndarray:
    awh, bwh = a[:, 2:] - a[:, :2], b[:, 2:] - b[:, :2]
    right = np.minimum(a[:, None, 2:] + awh[:, None] * buffer, b[:, 2:] + bwh * buffer)
    left = np.maximum(a[:, None, :2] - awh[:, None] * buffer, b[:, :2] - bwh * buffer)
    inter = np.maximum(right - left, 0).prod(-1)
    area = (awh.prod(-1)[:, None] + bwh.prod(-1)) * (1 + 2 * buffer) ** 2
    return inter / (area - inter)


def share_inside(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """How much of each box in a is inside each box in b, 0 to 1."""
    size = np.minimum(a[:, None, 2:4], b[:, 2:4]) - np.maximum(a[:, None, :2], b[:, :2])
    return np.maximum(size, 0).prod(-1) / np.maximum(a[:, 2:4] - a[:, :2], 1e-6).prod(-1)[:, None]


def _is_part(row: np.ndarray, objects: list[np.ndarray]) -> bool:
    """The model sometimes finds a large person twice: once whole, and once only the body."""
    if not objects:
        return False
    others = np.array(objects)
    size = (row[2:4] - row[:2]).prod() / (others[:, 2:4] - others[:, :2]).prod(-1)
    # A much smaller one is somebody else, far away.
    larger = (size < 1) & (size >= 0.08) & (others[:, 5:] == row[5:]).all(axis=1)
    return bool((share_inside(row[None], others)[0][larger] >= 0.75).any())


def _similarity(
    tracks: list[_Track], boxes: np.ndarray, now: float, buffer: float = BUFFER
) -> np.ndarray:
    if not tracks or not len(boxes):
        return np.zeros((len(tracks), len(boxes)))
    predicted = np.array([t.predict(now) for t in tracks])
    # Wider matching boxes can overlap even when the detections do not.
    return _overlap(predicted, boxes, buffer)


def _assign(cost: np.ndarray) -> list[tuple[int, int]]:
    """Pairs of rows and columns with the lowest total cost (Hungarian algorithm)."""
    if cost.shape[0] > cost.shape[1]:
        return sorted((r, c) for c, r in _assign(cost.T))
    rows, cols = cost.shape
    cost = np.pad(cost, ((1, 0), (1, 0)))  # index 0 means "free"
    row_price, col_price = np.zeros(rows + 1), np.zeros(cols + 1)
    row_of = np.zeros(cols + 1, dtype=int)
    for row in range(1, rows + 1):
        row_of[0] = row
        col = 0
        slack = np.full(cols + 1, np.inf)
        came_from = np.zeros(cols + 1, dtype=int)
        done = np.zeros(cols + 1, dtype=bool)
        while row_of[col]:
            done[col] = True
            r = row_of[col]
            reduced = cost[r] - row_price[r] - col_price
            better = ~done & (reduced < slack)
            slack[better], came_from[better] = reduced[better], col
            next_col = int(np.where(done, np.inf, slack).argmin())
            step = slack[next_col]
            row_price[row_of[done]] += step
            col_price[done] -= step
            slack[~done] -= step
            col = next_col
        while col:
            row_of[col] = row_of[came_from[col]]
            col = came_from[col]
    return sorted((int(row_of[c]) - 1, c - 1) for c in range(1, cols + 1) if row_of[c])


def _match(cost: np.ndarray, limit: float) -> tuple[list[tuple[int, int]], list[int], list[int]]:
    """Best pairs with cost up to limit, then the rows and columns without a pair."""
    rows, cols = np.nonzero(cost <= limit)
    pairs = list(zip(rows.tolist(), cols.tolist(), strict=True))
    if len(set(rows)) < len(rows) or len(set(cols)) < len(cols):
        # Exclude rows and columns with no possible match before solving the ambiguous pairs.
        r, c = np.unique(rows), np.unique(cols)
        reduced = np.minimum(cost[np.ix_(r, c)], limit + 1e-4)
        pairs = [(int(r[i]), int(c[j])) for i, j in _assign(reduced) if reduced[i, j] <= limit]
    used_rows, used_cols = {r for r, _ in pairs}, {c for _, c in pairs}
    return (
        pairs,
        [r for r in range(cost.shape[0]) if r not in used_rows],
        [c for c in range(cost.shape[1]) if c not in used_cols],
    )


class ByteTrack:
    """Gives objects stable IDs. Weak boxes can only continue a confirmed track."""

    def __init__(self, threshold: float = 0.25, max_lost: float = LOST_SECONDS):
        self.threshold = threshold
        self.start_threshold = min(threshold + 0.1, 1.0)
        self.max_lost = max_lost
        self.next_id = 1
        self.tracks: list[_Track] = []
        self.first_seen: dict[int, tuple[np.ndarray, float]] = {}
        self._time: float | None = None
        self._far = 0.0  # the share of moving objects that moved too far, of about the last 100
        self.too_fast = False

    def _watch_speed(self, track: _Track, box: np.ndarray) -> None:
        moved = np.abs(box + box[[2, 3, 0, 1]] - track.box - track.box[[2, 3, 0, 1]])[:2] / 2
        share = np.hypot(*moved) / track.size
        if share > 0.1:  # it is not just standing there
            self._far += 0.01 * ((share > TOO_FAR) - self._far)
            self.too_fast = self._far > (0.4 if self.too_fast else 0.5)

    def update(self, detections: np.ndarray, now: float) -> list[tuple[int, int]]:
        """Take x1, y1, x2, y2, confidence rows and return (row, track ID) pairs."""
        first = self._time is None
        now = now if first else max(now, self._time)
        self._time = now
        self.first_seen.clear()
        boxes, scores = detections[:, :4], detections[:, 4]
        valid = np.isfinite(detections[:, :5]).all(axis=1) & (boxes[:, 2:] > boxes[:, :2]).all(
            axis=1
        )
        high = np.flatnonzero(valid & (scores >= self.threshold))
        low = np.flatnonzero(valid & (scores < self.threshold))
        seen: list[tuple[int, int]] = []

        def follow(track: _Track, row: int) -> None:
            if not track.lost:
                self._watch_speed(track, boxes[row])
            track.update(boxes[row], now)
            track.row = detections[row]
            if track.id is None:
                track.id, self.next_id = self.next_id, self.next_id + 1
            seen.append((int(row), track.id))

        known, new = [], []
        for t in self.tracks:
            if now - t.seen <= self.max_lost:
                (known if t.id is not None else new).append(t)

        # Known tracks take the confident boxes. Give the latest observations priority.
        affinity = _similarity(known, boxes[high], now) * scores[high]
        affinity -= np.array([0.04 if t.lost else 0.0 for t in known])[:, None]
        pairs, left, free = _match(1 - affinity, MATCH_LIMIT)
        for t, d in pairs:
            follow(known[t], high[d])

        # Weak boxes can keep a visible track, with a stricter overlap test.
        rest = [known[t] for t in left if not known[t].lost]
        lost = [known[t] for t in left if known[t].lost]
        if rest and len(low):
            predicted = np.array([t.predict(now) for t in rest])
            pairs, rest_left, _ = _match(1 - _overlap(predicted, boxes[low]), 0.5)
            for t, d in pairs:
                follow(rest[t], low[d])
            rest = [rest[t] for t in rest_left]

        # A fast object overlaps little. It is enough that one is where it should be by now.
        high = high[free]
        fast = [t for t in rest if t.is_fast(now)]
        pairs, _, free = _match(1 - _similarity(fast, boxes[high], now), MATCH_LIMIT)
        for t, d in pairs:
            follow(fast[t], high[d])
        for t in rest:
            t.lost = t.seen < now

        # Unmatched lost tracks can still match lower-scoring confident boxes by position.
        high = high[free]
        if lost and len(high):
            pairs, _, free = _match(1 - _similarity(lost, boxes[high], now), LOST_MATCH_LIMIT)
            for t, d in pairs:
                follow(lost[t], high[d])
            high = high[free]

        # A new object needs a second confident box, and must not be a part of a larger one.
        objects = [t.row for t in known if not t.lost]

        def confirm(pairs: list[tuple[int, int]]) -> None:
            for t, d in pairs:
                track, row = new[t], high[d]
                if _is_part(detections[row], objects):
                    continue
                self.first_seen[self.next_id] = (track.box, track.seen)
                follow(track, row)
                known.append(track)
                objects.append(track.row)

        similarity = _similarity(new, boxes[high], now) * scores[high]
        pairs, left, free = _match(1 - similarity, MATCH_LIMIT)
        confirm(pairs)
        new, high = [new[t] for t in left], high[free]
        # With few looks, a fast object is far from where it was first seen.
        reach = min(REACH * (now - max((t.seen for t in new), default=now)), REACH_LIMIT)
        if reach > BUFFER:
            similarity = _similarity(new, boxes[high], now, reach)
            pairs, _, free = _match(1 - similarity, MATCH_LIMIT)
            confirm(pairs)
            high = high[free]
        rows = [row for row in high if scores[row] >= self.start_threshold]
        objects += [detections[row] for row in rows]
        for row in rows:
            if _is_part(detections[row], objects):
                continue
            track = _Track(boxes[row], now)
            if first:
                follow(track, row)
            known.append(track)
        self.tracks = known
        return seen

    def visible(self) -> list[_Track]:
        return [t for t in self.tracks if t.id is not None and not t.lost]

    def uncertain(self) -> list[_Track]:
        """Objects that were seen only once, or just lost."""
        return [
            t
            for t in self.tracks
            if (t.id is None or t.lost) and self._time - t.seen < COAST_SECONDS
        ]

    def stay(self, now: float) -> None:
        """Nothing changed, so all visible objects are where they were."""
        self._time = now
        for t in self.visible():
            t.seen, t.vx, t.vy = now, 0.0, 0.0

    def quiet_seconds(self, distance: float, longest: float) -> float:
        """How long until an object moves by this part of its size."""
        if self.uncertain():
            return 0.0
        for t in self.visible():
            x1, y1, x2, y2 = t.box
            if speed := max(abs(t.vx), abs(t.vy)):
                longest = min(longest, distance * min(x2 - x1, y2 - y1) / speed)
        return longest

    def ids(self) -> set[int]:
        """IDs of all objects that are visible or lost for a short time."""
        return {t.id for t in self.tracks if t.id is not None}
