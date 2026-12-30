"""
ByteTrack multi-object tracking (Zhang et al., 2021, https://arxiv.org/abs/2110.06864).

Follows the behaviour of the ByteTrack in supervision 0.30 (MIT, Copyright (c) 2022
Roboflow), which was removed in supervision 0.31. Only needs NumPy.
"""

import numpy as np

# Kalman noise, relative to the box height. The state is (center x, center y, w / h, h).
_POS, _VEL = 1 / 20, 1 / 160
_SCALE_WITH_HEIGHT = np.array([True, True, False, True])


def _noise(height: float, relative: float, ratio: float) -> np.ndarray:
    """Variance of each state value. The w / h ratio does not depend on the box size."""
    return np.where(_SCALE_WITH_HEIGHT, relative * height, ratio) ** 2


class _Track:
    """
    One object. The four state values are independent, so each has its own small filter:
    a value, its speed, and their covariances.
    """

    def __init__(self, box: np.ndarray, frame: int):
        self.id: int | None = None  # set when the object is seen a second time
        self.lost = False
        self.start_frame = self.frame = frame
        self.pos = _to_state(box)
        self.vel = np.zeros(4)
        h = self.pos[3]
        self.p_pos = _noise(h, 2 * _POS, 1e-2)
        self.p_mix = np.zeros(4)
        self.p_vel = _noise(h, 10 * _VEL, 1e-5)

    def predict(self) -> None:
        if self.lost:
            self.vel[3] = 0
        h = self.pos[3]
        self.pos = self.pos + self.vel
        self.p_pos = self.p_pos + 2 * self.p_mix + self.p_vel + _noise(h, _POS, 1e-2)
        self.p_mix = self.p_mix + self.p_vel
        self.p_vel = self.p_vel + _noise(h, _VEL, 1e-5)

    def update(self, box: np.ndarray, frame: int) -> None:
        total = self.p_pos + _noise(self.pos[3], _POS, 1e-1)
        gain_pos, gain_vel = self.p_pos / total, self.p_mix / total
        error = _to_state(box) - self.pos
        self.pos = self.pos + gain_pos * error
        self.vel = self.vel + gain_vel * error
        self.p_pos = self.p_pos - gain_pos * gain_pos * total
        self.p_mix = self.p_mix - gain_pos * gain_vel * total
        self.p_vel = self.p_vel - gain_vel * gain_vel * total
        self.lost = False
        self.frame = frame

    @property
    def box(self) -> np.ndarray:
        x, y, ratio, h = self.pos
        w = ratio * h
        return np.array([x - w / 2, y - h / 2, x + w / 2, y + h / 2])


def _to_state(box: np.ndarray) -> np.ndarray:
    x1, y1, x2, y2 = box
    return np.array([(x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / (y2 - y1), y2 - y1])


def _iou(tracks: list[_Track], boxes: np.ndarray) -> np.ndarray:
    """Overlap of each track with each box."""
    if not tracks or not len(boxes):
        return np.zeros((len(tracks), len(boxes)))
    a = np.array([t.box for t in tracks])[:, None]
    b = boxes[None]
    size = np.clip(np.minimum(a[..., 2:], b[..., 2:]) - np.maximum(a[..., :2], b[..., :2]), 0, None)
    inter = size.prod(-1)
    areas = (a[..., 2:] - a[..., :2]).prod(-1) + (b[..., 2:] - b[..., :2]).prod(-1)
    return inter / (areas - inter)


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
    pairs = []
    if cost.size:
        pairs = [(r, c) for r, c in _assign(np.minimum(cost, limit + 1e-4)) if cost[r, c] <= limit]
    used_rows, used_cols = {r for r, _ in pairs}, {c for _, c in pairs}
    return (
        pairs,
        [r for r in range(cost.shape[0]) if r not in used_rows],
        [c for c in range(cost.shape[1]) if c not in used_cols],
    )


class ByteTrack:
    """
    Gives objects a stable ID over the frames of one video.

    Boxes above `threshold` start and continue tracks. Boxes below it only continue them.
    A lost object keeps its ID for `max_lost` frames.
    """

    def __init__(self, threshold: float = 0.25, max_lost: int = 30):
        self.threshold = threshold
        self.start_threshold = min(threshold + 0.1, 1.0)
        self.max_lost = max_lost
        self.frame = 0
        self.next_id = 1
        self.tracks: list[_Track] = []

    def update(self, detections: np.ndarray) -> list[tuple[int, int]]:
        """
        Take the detections of the next frame, as rows that start with
        x1, y1, x2, y2, confidence. Returns (row, track ID) pairs.
        """
        self.frame += 1
        boxes, scores = detections[:, :4].astype(float), detections[:, 4].astype(float)
        valid = np.isfinite(detections[:, :5]).all(axis=1) & (boxes[:, 2:] > boxes[:, :2]).all(
            axis=1
        )
        high = np.flatnonzero(valid & (scores >= self.threshold))
        low = np.flatnonzero(valid & (scores < self.threshold))
        seen: list[tuple[int, int]] = []

        def follow(track: _Track, row: int) -> None:
            track.update(boxes[row], self.frame)
            if track.id is None:
                track.id, self.next_id = self.next_id, self.next_id + 1
            seen.append((int(row), track.id))

        # 1. Known tracks take the confident boxes.
        known = [t for t in self.tracks if t.id is not None]
        known.sort(key=lambda t: t.lost)
        new = [t for t in self.tracks if t.id is None]
        for track in known:
            track.predict()
        pairs, left, free = _match(1 - _iou(known, boxes[high]) * scores[high], 0.8)
        for t, d in pairs:
            follow(known[t], high[d])

        # 2. Tracks from the last frame without a box take the weak ones.
        rest = [known[t] for t in left if not known[t].lost]
        pairs, left, _ = _match(1 - _iou(rest, boxes[low]), 0.5)
        for t, d in pairs:
            follow(rest[t], low[d])
        for t in left:
            rest[t].lost = True

        # 3. Tracks that were seen once need a second box, or they are dropped.
        high = high[free]
        pairs, left, free = _match(1 - _iou(new, boxes[high]) * scores[high], 0.7)
        for t, d in pairs:
            follow(new[t], high[d])
        dropped = {id(new[t]) for t in left}

        # 4. Confident boxes that are left start new tracks.
        started = []
        for row in high[free]:
            if scores[row] >= self.start_threshold:
                track = _Track(boxes[row], self.frame)
                if self.frame == 1:
                    follow(track, row)
                started.append(track)

        self.tracks = [
            t
            for t in self.tracks + started
            if id(t) not in dropped and self.frame - t.frame <= self.max_lost
        ]
        self._remove_duplicates()
        kept = self.ids()
        return [(row, track_id) for row, track_id in seen if track_id in kept]

    def ids(self) -> set[int]:
        """IDs of all objects that are visible or lost for a short time."""
        return {t.id for t in self.tracks if t.id is not None}

    def _remove_duplicates(self) -> None:
        """When a lost track covers a visible one, keep the older track."""
        visible = [t for t in self.tracks if not t.lost]
        lost = [t for t in self.tracks if t.lost]
        if not visible or not lost:
            return
        drop = set()
        for i, j in np.argwhere(_iou(visible, np.array([t.box for t in lost])) > 0.95):
            a, b = visible[i], lost[j]
            older_is_visible = a.frame - a.start_frame > b.frame - b.start_frame
            drop.add(id(b if older_is_visible else a))
        self.tracks = [t for t in self.tracks if id(t) not in drop]
