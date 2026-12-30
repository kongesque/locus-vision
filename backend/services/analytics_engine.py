"""Detection, tracking and counting for one video or camera."""

import time
from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from services.onnx_detector import DEFAULT_CONFIDENCE, get_detector
from services.tracker import ByteTrack

MOTION_WIDTH = 320  # frames are shrunk to this width to look for motion
MOTION_PIXELS = 60  # changed pixels that count as motion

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
    zone_events: list[dict] = field(default_factory=list)
    line_events: list[dict] = field(default_factory=list)
    track_events: list[dict] = field(default_factory=list)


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
        self.tracker = ByteTrack(threshold=confidence)
        self.motion = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=16, detectShadows=False
        )
        self.zones = [z for z in map(self._parse_zone, zones or []) if z]
        self.classes = self._class_ids(classes)

        self.total_count = 0
        self.zone_counts = {z.id: 0 for z in self.zones}
        self.last_result: FrameResult | None = None

        # Per visible object, dropped when the tracker drops it
        self._last_seen: dict[int, float] = {}
        self._last_center: dict[int, tuple[float, float]] = {}
        self._labels: dict[int, str] = {}
        self._entered: dict[int, dict[str, float]] = {}  # track -> zone -> time
        self._counted: dict[int, set[str]] = {}  # track -> zones it was counted in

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

    def _wanted_classes(self) -> list[int] | None:
        """Classes the detector has to report. None means all."""
        if self.classes:
            return self.classes
        if not self.zones or any(not z.classes for z in self.zones):
            return None
        return sorted({c for z in self.zones for c in z.classes})

    # ── Processing ───────────────────────────────────────────────

    def process_frame(self, frame: np.ndarray, now: float | None = None) -> FrameResult:
        """
        Analyse the next frame. `now` is its time in seconds.
        Without motion, the detector does not run and the last boxes are kept.
        """
        now = time.time() if now is None else now
        if not self._has_motion(frame) and self.last_result is not None:
            return self._repeat_last(now)

        h, w = frame.shape[:2]
        detections = self.detector.detect(frame, self.confidence, self._wanted_classes())
        result = FrameResult()
        for row, track_id in self.tracker.update(detections):
            x1, y1, x2, y2, conf, class_id = (float(v) for v in detections[row])
            self._process_object(
                result, track_id, int(class_id), conf, (x1, y1, x2, y2), (w, h), now
            )
        self._forget_lost(result)

        result.total_count = self.total_count
        result.zone_counts = dict(self.zone_counts)
        self.last_result = result
        return result

    def finish(self) -> FrameResult:
        """End of the video or stream: objects still in a zone leave it."""
        result = FrameResult(total_count=self.total_count, zone_counts=dict(self.zone_counts))
        for track_id in list(self._last_seen):
            self._forget(result, track_id)
        return result

    def _has_motion(self, frame: np.ndarray) -> bool:
        h, w = frame.shape[:2]
        size = (MOTION_WIDTH, max(1, MOTION_WIDTH * h // w))
        mask = self.motion.apply(cv2.resize(frame, size, interpolation=cv2.INTER_AREA))
        mask = cv2.dilate(cv2.erode(mask, None, iterations=1), None, iterations=2)
        return cv2.countNonZero(mask) >= MOTION_PIXELS

    def _repeat_last(self, now: float) -> FrameResult:
        boxes = []
        for box in self.last_result.boxes:
            entered = self._entered.get(box["id"])
            dwell = now - min(entered.values()) if entered else 0.0
            boxes.append({**box, "dwell_time": dwell})
            self._last_seen[box["id"]] = now
        self.last_result = replace(
            self.last_result,
            boxes=boxes,
            zone_events=[],
            line_events=[],
            track_events=[],
        )
        return self.last_result

    def _process_object(self, result, track_id, class_id, conf, box, size, now) -> None:
        x1, y1, x2, y2 = box
        center = ((x1 + x2) / 2, (y1 + y2) / 2)
        previous = self._last_center.get(track_id)
        label = self.detector.names.get(class_id, f"class_{class_id}")
        self._last_seen[track_id] = now
        self._last_center[track_id] = center
        self._labels[track_id] = label
        result.track_events.append(
            {
                "timestamp": now,
                "x": center[0] / size[0],  # relative to the frame, 0 to 1
                "y": center[1] / size[1],
            }
        )

        inside: list[Zone] = []
        crossed_line = False
        for zone in self.zones:
            if zone.classes and class_id not in zone.classes:
                continue
            points = zone.points * size
            if not zone.is_line:
                if cv2.pointPolygonTest(points.astype(np.float32), center, False) >= 0:
                    inside.append(zone)
            elif previous:
                direction = crossing_direction(previous, center, points[0], points[-1])
                if direction:
                    crossed_line = True
                    self._count(track_id, zone.id)
                    self._add_line_event(result, zone, track_id, label, direction, now)

        entered = self._entered.setdefault(track_id, {})
        for zone in inside:
            if zone.id not in entered:
                entered[zone.id] = now
                self._count(track_id, zone.id)
                self._add_zone_event(result, zone.id, "enter", track_id, label, now, 0.0)
        for zone_id in entered.keys() - {z.id for z in inside}:
            dwell = now - entered.pop(zone_id)
            self._add_zone_event(result, zone_id, "exit", track_id, label, now, dwell)
        if not self.zones:
            self._count(track_id, None)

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
                "zones": [z.name for z in inside],
                "is_counted": track_id in self._counted,
                "dwell_time": now - min(entered.values()) if entered else 0.0,
            }
        )

    def _count(self, track_id: int, zone_id: str | None) -> None:
        """Count an object once in total, and once per zone."""
        if track_id not in self._counted:
            self._counted[track_id] = set()
            self.total_count += 1
        if zone_id is not None and zone_id not in self._counted[track_id]:
            self._counted[track_id].add(zone_id)
            self.zone_counts[zone_id] += 1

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

    def _forget_lost(self, result: FrameResult) -> None:
        for track_id in self._last_seen.keys() - self.tracker.ids():
            self._forget(result, track_id)

    def _forget(self, result: FrameResult, track_id: int) -> None:
        """Drop an object that is gone. It left its zones when it was last seen."""
        seen = self._last_seen.pop(track_id)
        label = self._labels.pop(track_id)
        for zone_id, entered in self._entered.pop(track_id, {}).items():
            self._add_zone_event(result, zone_id, "exit", track_id, label, seen, seen - entered)
        self._last_center.pop(track_id)
        self._counted.pop(track_id, None)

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
