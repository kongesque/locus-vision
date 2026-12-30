"""Finds the parts of a picture that changed since the detector last looked at them."""

import cv2
import numpy as np

CELL = 32  # pixels, the step in which a YOLO model can change its size
BLUR = 7  # pixels, against noise
DIFFERENCE = 4  # levels of 255 after the blur
# One cell around a change. The detector finds less without surroundings.
MARGIN = np.ones((3, 3), np.uint8)
RUN_COST = 16  # cells. One more run of the model costs as much as this area
WHOLE_SHARE = 0.5  # when more than this changed, look at everything. More misses people at night
Area = tuple[int, int, int, int]  # x1, y1, x2, y2


def _size(area: Area) -> int:
    return (area[2] - area[0]) * (area[3] - area[1])


def _merge(areas: list[Area]) -> list[Area]:
    """Join areas when one larger run costs less than two."""
    done: list[Area] = []
    while areas:
        a = areas.pop()
        for b in done:
            both = min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])
            if _size(both) <= _size(a) + _size(b) + RUN_COST:
                done.remove(b)
                areas.append(both)
                break
        else:
            done.append(a)
    return done


def _cells(box: np.ndarray) -> tuple[slice, slice]:
    """The cells under a box, and next to it when it ends close to them."""
    x1, y1 = np.maximum(box[:2] - 2, 0) // CELL
    x2, y2 = (box[2:] + 2) // CELL + 1
    return slice(int(y1), int(y2)), slice(int(x1), int(x2))


class Changes:
    def __init__(self):
        self._now: np.ndarray | None = None  # the picture of the last find()
        self._seen: np.ndarray | None = None  # each part as the detector last saw it

    def find(self, picture: np.ndarray, known: np.ndarray, uncertain: np.ndarray) -> list[Area]:
        """
        Areas to look at, in whole cells. Known boxes at a change are inside completely.
        Uncertain boxes are always inside.
        """
        h, w = picture.shape[:2]
        self._now = cv2.blur(picture, (BLUR, BLUR))
        if self._seen is None or self._seen.shape != picture.shape:
            self._seen = None
            return [(0, 0, w, h)]
        difference = cv2.absdiff(self._now, self._seen)
        rows, cols = h // CELL, w // CELL
        most = difference.reshape(rows, CELL, cols, CELL * 3).max(axis=(1, 3))
        cells = cv2.dilate((most > DIFFERENCE).astype(np.uint8), MARGIN)
        if not len(uncertain) and not cells.any():
            return []

        for box in uncertain:
            cells[_cells(box)] = 1
        parts = [_cells(box) for box in known]
        while touched := [part for part in parts if cells[part].any()]:
            for part in touched:
                cells[part] = 1
            parts = [part for part in parts if part not in touched]

        count, _, stats, _ = cv2.connectedComponentsWithStats(cells)
        areas = _merge([(x, y, x + n, y + m) for x, y, n, m, _ in stats[1:count].tolist()])
        cost = sum(map(_size, areas)) + RUN_COST * len(areas)
        if cost >= WHOLE_SHARE * (rows * cols + RUN_COST):
            return [(0, 0, w, h)]
        return [tuple(CELL * n for n in area) for area in areas]

    def looked(self, areas: list[Area]) -> None:
        """The detector has seen these areas of the last picture."""
        if self._seen is None:
            self._seen = self._now
        for x1, y1, x2, y2 in areas:
            self._seen[y1:y2, x1:x2] = self._now[y1:y2, x1:x2]
