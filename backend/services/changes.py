"""Finds the parts of a picture that changed since the detector last looked at them."""

import cv2
import numpy as np

CELL = 32  # pixels, the step in which a YOLO model can change its size
DIFFERENCE = 8  # levels of 255, less is noise
MARGIN = 32  # pixels around a change, the detector finds less without surroundings
WHOLE_SHARE = 0.5  # when more than this changed, look at everything
RUN_COST = 16  # cells. One more run of the model costs as much as this area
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


class Changes:
    def __init__(self):
        self._seen: np.ndarray | None = None  # each part as the detector last saw it

    def find(self, picture: np.ndarray, boxes: np.ndarray) -> list[Area]:
        """Areas to look at, in whole cells. Objects at a change are inside with their box."""
        h, w = picture.shape[:2]
        if self._seen is None or self._seen.shape != picture.shape:
            return [(0, 0, w, h)]
        b, g, r = cv2.split(cv2.absdiff(picture, self._seen))
        _, mask = cv2.threshold(cv2.max(cv2.max(b, g), r), DIFFERENCE, 255, cv2.THRESH_BINARY)
        mask = cv2.erode(mask, None)
        if not cv2.countNonZero(mask):
            return []
        mask = cv2.dilate(mask, np.ones((2 * MARGIN + 1,) * 2, np.uint8))
        rows, cols = h // CELL, w // CELL
        cells = mask.reshape(rows, CELL, cols, CELL).max(axis=(1, 3))
        for x1, y1, x2, y2 in boxes:
            part = np.s_[
                max(0, int((y1 - 2) // CELL)) : int((y2 + 2) // CELL) + 1,
                max(0, int((x1 - 2) // CELL)) : int((x2 + 2) // CELL) + 1,
            ]
            if cells[part].any():
                cells[part] = 255
        count, _, stats, _ = cv2.connectedComponentsWithStats(cells)
        areas = _merge([(x, y, x + n, y + m) for x, y, n, m, _ in stats[1:count].tolist()])
        if sum(map(_size, areas)) + RUN_COST * len(areas) >= WHOLE_SHARE * (rows * cols + RUN_COST):
            return [(0, 0, w, h)]
        return [tuple(CELL * n for n in area) for area in areas]

    def looked(self, picture: np.ndarray, areas: list[Area]) -> None:
        """The detector has seen these areas."""
        if self._seen is None or self._seen.shape != picture.shape:
            self._seen = picture.copy()
        for x1, y1, x2, y2 in areas:
            self._seen[y1:y2, x1:x2] = picture[y1:y2, x1:x2]
