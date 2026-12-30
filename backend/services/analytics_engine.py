"""Detection, tracking and counting for one video or camera."""

import time
from dataclasses import dataclass, field, replace
from math import hypot

import cv2
import numpy as np

from services.changes import Changes
from services.onnx_detector import DEFAULT_CONFIDENCE, get_detector
from services.tracker import ByteTrack

WHOLE_SECONDS = 0.8  # at least this often, look at the whole picture
STILL_SECONDS = 3.0  # the same when nothing changes at all
WAIT_SECONDS = 0.15  # longest wait to the next look
WAIT_DISTANCE = 0.4  # or until an object moved by this part of its size
BOUNDARY_FRACTION = 0.05
VEHICLES = {"car", "truck", "bus", "train"}

# Colors are in the BGR order of OpenCV.
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
SEEN, COUNTED, INSIDE = (200, 200, 200), (150, 200, 110), (90, 175, 235)
FONT = cv2.FONT_HERSHEY_SIMPLEX


@dataclass
class Zone:
    id: str
    name: str
    points: np.ndarray  # relative to the frame, 0 to 1
    color: tuple[int, int, int]
    classes: list[int]  # empty: all classes
    is_line: bool
    direction: str  # lines only: "both", "in" or "out"


@dataclass
class FrameResult:
    """What was found in one frame. The event lists only hold what is new in this frame."""

    boxes: list[dict] = field(default_factory=list)
    total_count: int = 0
    zone_counts: dict[str, int] = field(default_factory=dict)
    zone_now: dict[str, int] = field(default_factory=dict)  # objects inside, not for lines
    zone_events: list[dict] = field(default_factory=list)
    line_events: list[dict] = field(default_factory=list)
    positions: list[tuple[float, float]] = field(default_factory=list)  # 0 to 1


@dataclass(slots=True)
class _Object:
    label: int
    candidate: int
    votes: int = 0
    timestamp: float = 0.0
    clock: float = 0.0
    center: tuple[float, float] | None = None
    row: np.ndarray | None = None  # the last detection
    entered: dict[str, float] = field(default_factory=dict)
    counted: set[str | None] = field(default_factory=set)
    # Last side outside a line's margin, and a crossing waiting for confirmation.
    lines: dict[str, tuple[int, str | None]] = field(default_factory=dict)

    def update_label(self, label: int) -> None:
        if label == self.label:
            self.votes = 0
        else:
            self.votes = self.votes + 1 if label == self.candidate else 1
            self.candidate = label
            if self.votes >= 3:
                self.label = label
                self.votes = 0


def _side(p, a, b) -> float:
    """Which side of the line a-b the point p is on. The sign flips across the line."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def crossing_direction(start, end, line_a, line_b) -> str | None:
    """How a move from start to end crosses a line: "in", "out", or None if it does not."""
    before, after = _side(start, line_a, line_b), _side(end, line_a, line_b)
    if (before > 0) == (after > 0):
        return None
    if (_side(line_a, start, end) > 0) == (_side(line_b, start, end) > 0):
        return None
    return "in" if after > before else "out"


def _parse_color(hex_color: str) -> tuple[int, int, int]:
    """#rrggbb to the BGR order OpenCV uses."""
    try:
        value = bytes.fromhex(hex_color.lstrip("#"))
        return value[2], value[1], value[0]
    except (ValueError, IndexError):
        return 0, 255, 0


def _drawing_size(frame: np.ndarray) -> tuple[float, int]:
    """Text size and line width, so that drawings look the same at each resolution."""
    size = max(frame.shape[0] / 720, 0.5)
    return size, max(1, round(size))


class AnalyticsEngine:
    """Keeps the state of one video or camera from frame to frame. Not thread-safe."""

    def __init__(
        self,
        model_name: str,
        zones: list[dict] | None = None,
        classes: list[str] | None = None,
        confidence: float = DEFAULT_CONFIDENCE,
    ):
        self.detector = get_detector(model_name)
        self.confidence = confidence
        self.detection_floor = min(confidence, max(0.1, min(0.25, confidence / 2)))
        self.tracker = ByteTrack(threshold=confidence)
        self.changes = Changes()
        self.zones = [z for z in map(self._parse_zone, zones or []) if z]
        self.classes = self._class_ids(classes)
        self._wanted = self._wanted_classes()
        vehicles = {i for i, name in self.detector.names.items() if name in VEHICLES}
        detection_classes = self._wanted
        if detection_classes & vehicles:
            detection_classes = detection_classes | vehicles
        self._detection_classes = sorted(detection_classes) or None
        self._size = (0, 0)
        self._shapes = []
        self._last_whole = float("-inf")
        self._still = False
        self.wait = 0.0  # seconds until it is worth to look again

        self.total_count = 0
        self.zone_counts = {z.id: 0 for z in self.zones}
        self.last_result: FrameResult | None = None
        self._objects: dict[int, _Object] = {}

    # ── Setup ────────────────────────────────────────────────────

    def _class_ids(self, names: list[str] | None) -> list[int]:
        return [i for i, name in self.detector.names.items() if name in (names or [])]

    def _parse_zone(self, zone: dict) -> Zone | None:
        points = [[p["x"], p["y"]] for p in zone.get("points", [])]
        is_line = zone.get("type") == "line"
        if len(points) < (2 if is_line else 3):
            return None
        zone_id = str(zone.get("id", ""))
        return Zone(
            id=zone_id,
            name=zone.get("name") or zone_id[:8],
            points=np.array(points, dtype=np.float32),
            color=_parse_color(zone.get("color") or ""),
            classes=self._class_ids(zone.get("classes")),
            is_line=is_line,
            direction=zone.get("direction") or "both",
        )

    def _wanted_classes(self) -> set[int]:
        """An empty set means all classes."""
        if self.classes:
            return set(self.classes)
        if not self.zones or any(not z.classes for z in self.zones):
            return set()
        return {c for z in self.zones for c in z.classes}

    # ── Processing ───────────────────────────────────────────────

    def process_frame(
        self, frame: np.ndarray, now: float | None = None, *, clock: float | None = None
    ) -> FrameResult:
        """Analyse a frame. Use the video time or a monotonic clock for elapsed time."""
        if now is None:
            now = time.time()
            clock = time.monotonic() if clock is None else clock
        elif clock is None:
            clock = now
        detections = self._detect(frame, clock)
        if detections is None:
            for track_id in self.tracker.stay(clock):
                self._objects[track_id].timestamp = now
                self._objects[track_id].clock = clock
            return self.follow(clock)

        h, w = frame.shape[:2]
        if self._size != (w, h):
            self._size = (w, h)
            self._shapes = []
            for zone in self.zones:
                points = zone.points * np.array(self._size, dtype=np.float32)
                if zone.is_line:
                    a, b = tuple(map(float, points[0])), tuple(map(float, points[-1]))
                    length = hypot(b[0] - a[0], b[1] - a[1])
                    if length:
                        self._shapes.append((zone, (a, b), length))
                else:
                    self._shapes.append((zone, points, float(np.ptp(points, axis=0).min()) / 5))

        result = FrameResult()
        for row, track_id in self.tracker.update(detections, clock):
            x1, y1, x2, y2, conf, class_id = (float(v) for v in detections[row])
            self._process_object(
                result, track_id, int(class_id), conf, (x1, y1, x2, y2), now, clock
            )
            self._objects[track_id].row = detections[row]
        for track_id in self._objects.keys() - self.tracker.ids():
            self._forget(result, track_id)

        result.total_count = self.total_count
        result.zone_counts = dict(self.zone_counts)
        result.zone_now = {z.id: 0 for z in self.zones if not z.is_line}
        for obj in self._objects.values():
            for zone_id in obj.entered:
                result.zone_now[zone_id] += 1
        self.last_result = result
        self.wait = self.tracker.quiet_seconds(WAIT_DISTANCE, WAIT_SECONDS)
        return result

    def finish(self) -> FrameResult:
        """End of the video or stream: objects still in a zone leave it."""
        result = FrameResult(total_count=self.total_count, zone_counts=dict(self.zone_counts))
        for track_id in list(self._objects):
            self._forget(result, track_id)
        return result

    def _detect(self, frame: np.ndarray, clock: float) -> np.ndarray | None:
        """Objects in the frame, or None if nothing changed. Only looks where something changed."""
        picture, scale, pad_x, pad_y = self.detector.prepare(frame)
        offset = np.array([pad_x, pad_y, pad_x, pad_y])
        seen = {t.id for t in self.tracker.tracks if t.id is not None and not t.lost}
        known = np.array([self._objects[i].row for i in seen]).reshape(-1, 6)
        boxes = known[:, :4] * scale + offset
        h, w = picture.shape[:2]
        areas = self.changes.find(picture, boxes)
        self._still &= not areas and not any(t.lost for t in self.tracker.tracks)
        due = self._last_whole + (STILL_SECONDS if self._still else WHOLE_SECONDS)
        everything = [(0, 0, w, h)]
        if clock >= due or (areas and not self.detector.any_size):
            self._still = not areas
            areas = everything
        if not areas:
            return None
        if areas == everything:
            self._last_whole = clock
        found = self.detector.look(picture, areas, self.detection_floor, self._detection_classes)
        self.changes.looked(picture, areas)
        found[:, :4] = (found[:, :4] - offset) / scale
        # Nothing changed at the other objects, so they are still there.
        gone = np.zeros(len(known), dtype=bool)
        for x1, y1, x2, y2 in areas:
            gone |= (boxes[:, :2] >= [x1 - 2, y1 - 2]).all(1) & (boxes[:, 2:] <= [x2 + 2, y2 + 2]).all(1)
        return np.concatenate([found, known[~gone]]) if len(known) else found

    def follow(self, clock: float) -> FrameResult:
        """The last result, with the objects where they should be by now."""
        tracks = {t.id: t for t in self.tracker.tracks}
        boxes = []
        for box in self.last_result.boxes:
            entered = self._objects[box["id"]].entered
            dwell = clock - min(entered.values()) if entered else 0.0
            x, y, _, _ = tracks[box["id"]].predict(clock)
            boxes.append({**box, "x": round(x, 1), "y": round(y, 1), "dwell_time": dwell})
        return replace(self.last_result, boxes=boxes, zone_events=[], line_events=[])

    @staticmethod
    def _cross_line(obj, zone_id, previous, first_center, center, a, b, band) -> str | None:
        after = _side(center, a, b)
        side = 1 if after > band else -1 if after < -band else 0
        stable, pending = obj.lines.get(zone_id, (0, None))
        if first_center is not None:
            before = _side(first_center, a, b)
            stable = 1 if before > band else -1 if before < -band else 0
            previous = first_center
        if stable and previous is not None:
            if (after > 0) == (stable > 0):
                pending = None
            elif pending is None:
                pending = crossing_direction(previous, center, a, b)
        direction = pending if side and side != stable else None
        obj.lines[zone_id] = (side, None) if side else (stable, pending)
        return direction

    def _process_object(self, result, track_id, class_id, conf, box, now, clock) -> None:
        x1, y1, x2, y2 = box
        center = ((x1 + x2) / 2, (y1 + y2) / 2)
        obj = self._objects.get(track_id)
        first_center = None
        if obj is None:
            obj = self._objects[track_id] = _Object(class_id, class_id)
            first = self.tracker.first_boxes.get(track_id)
            if first is not None:
                first_center = (float(first[0] + first[2]) / 2, float(first[1] + first[3]) / 2)
        elif conf >= self.confidence:
            obj.update_label(class_id)
        previous = obj.center
        obj.timestamp, obj.clock, obj.center = now, clock, center
        class_id = obj.label
        label = self._label(class_id)
        wanted = not self._wanted or class_id in self._wanted
        if wanted:
            w, h = self._size
            result.positions.append((center[0] / w, center[1] / h))

        inside: list[str] = []
        crossed_line = False
        margin = min(8.0, max(1.0, BOUNDARY_FRACTION * min(x2 - x1, y2 - y1)))
        for zone, shape, scale in self._shapes:
            allowed = wanted and (not zone.classes or class_id in zone.classes)
            if zone.is_line:
                if allowed:
                    direction = self._cross_line(
                        obj, zone.id, previous, first_center, center, *shape, margin * scale
                    )
                    if direction:
                        crossed_line = True
                        self._count(obj, zone.id)
                        self._add_line_event(result, zone, track_id, label, direction, now)
                else:
                    obj.lines.pop(zone.id, None)
                continue

            entered = zone.id in obj.entered
            band = min(margin, scale)
            threshold = -band if entered else band if previous is not None else 0
            if allowed and cv2.pointPolygonTest(shape, center, True) >= threshold:
                inside.append(zone.name)
                if not entered:
                    obj.entered[zone.id] = clock
                    self._count(obj, zone.id)
                    self._add_zone_event(result, zone.id, "enter", track_id, label, now, 0.0)
            elif entered:
                dwell = clock - obj.entered.pop(zone.id)
                self._add_zone_event(result, zone.id, "exit", track_id, label, now, dwell)

        if not wanted:
            return
        if not self.zones:
            self._count(obj, None)
        result.boxes.append(
            {
                "id": track_id,
                "x": round(x1, 1),
                "y": round(y1, 1),
                "w": round(x2 - x1, 1),
                "h": round(y2 - y1, 1),
                "class": class_id,
                "conf": round(conf, 2),
                "label": label,
                "in_zone": bool(inside) or crossed_line,
                "zones": inside,
                "is_counted": bool(obj.counted),
                "dwell_time": clock - min(obj.entered.values()) if obj.entered else 0.0,
            }
        )

    def _count(self, obj: _Object, zone_id: str | None) -> None:
        """Count an object once in total, and once per zone."""
        if not obj.counted:
            self.total_count += 1
        if zone_id not in obj.counted:
            obj.counted.add(zone_id)
            if zone_id is not None:
                self.zone_counts[zone_id] += 1

    def _label(self, class_id: int) -> str:
        return self.detector.names.get(class_id) or f"class_{class_id}"

    def _zone_name(self, zone_id: str) -> str:
        return next((z.name for z in self.zones if z.id == zone_id), zone_id)

    def _add_zone_event(self, result, zone_id, event_type, track_id, label, now, dwell) -> None:
        result.zone_events.append(
            {
                "timestamp": now,
                "zone_id": zone_id,
                "zone": self._zone_name(zone_id),
                "event_type": event_type,
                "track_id": track_id,
                "label": label,
                "dwell_time": dwell,
            }
        )

    def _add_line_event(self, result, zone, track_id, label, direction, now) -> None:
        result.line_events.append(
            {
                "timestamp": now,
                "line_id": zone.id,
                "zone": zone.name,
                "direction": direction,
                "wrong_way": zone.direction not in ("both", direction),
                "track_id": track_id,
                "label": label,
            }
        )

    def _forget(self, result: FrameResult, track_id: int) -> None:
        """A lost object left its zones when it was last seen."""
        obj = self._objects.pop(track_id)
        label = self._label(obj.label)
        for zone_id, entered in obj.entered.items():
            self._add_zone_event(
                result, zone_id, "exit", track_id, label, obj.timestamp, obj.clock - entered
            )

    # ── Drawing ──────────────────────────────────────────────────

    def draw_annotations(self, frame: np.ndarray, result: FrameResult) -> None:
        """Draw zones and boxes on the frame."""
        h, w = frame.shape[:2]
        size, line = _drawing_size(frame)
        shapes = [(zone, (zone.points * [w, h]).astype(np.int32)) for zone in self.zones]
        if any(not zone.is_line for zone in self.zones):
            overlay = frame.copy()
            for zone, points in shapes:
                if not zone.is_line:
                    cv2.fillPoly(overlay, [points], zone.color)
            cv2.addWeighted(overlay, 0.1, frame, 0.9, 0, frame)
        for zone, points in shapes:
            cv2.polylines(frame, [points], not zone.is_line, zone.color, line + 1, cv2.LINE_AA)

        pad = round(4 * size)
        for box in result.boxes:
            x1, y1 = int(box["x"]), int(box["y"])
            x2, y2 = int(box["x"] + box["w"]), int(box["y"] + box["h"])
            color = INSIDE if box["in_zone"] else COUNTED if box["is_counted"] else SEEN
            text = f"{box['label']} {box['id']}"
            if box["dwell_time"] > 0:
                text += f", {box['dwell_time']:.0f}s"
            (tw, th), _ = cv2.getTextSize(text, FONT, 0.5 * size, line)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, line + 1)
            cv2.rectangle(frame, (x1, y1 - th - 2 * pad), (x1 + tw + 2 * pad, y1), color, -1)
            cv2.putText(
                frame, text, (x1 + pad, y1 - pad), FONT, 0.5 * size, BLACK, line, cv2.LINE_AA
            )

    def draw_counts(self, frame: np.ndarray, result: FrameResult) -> None:
        size, line = _drawing_size(frame)
        lines = [f"{z.name}: {result.zone_counts.get(z.id, 0)}" for z in self.zones]
        for i, text in enumerate(lines or [f"Count: {result.total_count}"], start=1):
            position = (round(20 * size), round(36 * size * i))
            for color, thickness in ((BLACK, 4 * line), (WHITE, 2 * line)):
                cv2.putText(frame, text, position, FONT, size, color, thickness, cv2.LINE_AA)
