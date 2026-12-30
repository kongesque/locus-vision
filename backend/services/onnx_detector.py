"""YOLO object detection with ONNX Runtime on the CPU."""

import ast
import os
import re
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

from coco import COCO_NAMES
from config import settings
from services.metrics_collector import metrics_collector

DEFAULT_CONFIDENCE = 0.25
IOU_THRESHOLD = 0.45
CUT = 2  # pixels. Closer to the edge of an area, an object may go on outside

SUPPORTED_MODELS = (
    "Use a YOLOv8, YOLO11 or YOLO26 detection model exported to ONNX (FP32 or INT8) "
    "with nms=False and end2end=False. The output must be [1, 4 + classes, boxes]."
)


# In the metadata of models that read BGR bytes, height x width x 3. Others read RGB floats.
BGR_INPUT = {"color_order": "bgr"}


def letterbox(frame: np.ndarray, width: int, height: int) -> tuple[np.ndarray, float, int, int]:
    """Fit a frame into the model input. Returns (picture, scale, pad_x, pad_y)."""
    h, w = frame.shape[:2]
    scale = min(width / w, height / h)
    new_w, new_h = int(w * scale), int(h * scale)
    pad_x, pad_y = (width - new_w) // 2, (height - new_h) // 2

    canvas = np.full((height, width, 3), 114, dtype=np.uint8)
    canvas[pad_y : pad_y + new_h, pad_x : pad_x + new_w] = cv2.resize(frame, (new_w, new_h))
    return canvas, scale, pad_x, pad_y


def _session_options() -> ort.SessionOptions:
    options = ort.SessionOptions()
    # Threads sleep while they wait. On a Raspberry Pi 5 this and one free core for
    # the cameras cost 4% speed and save 40% CPU.
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    cores = os.cpu_count() or 1
    if 1 < cores <= 4:
        options.intra_op_num_threads = cores - 1
    return options


class OnnxDetector:
    """One loaded YOLO model. Safe to share between streams."""

    def __init__(self, model_path: str | Path):
        """Load and check the model. Raises ValueError if the app cannot read its output."""
        self.model_name = Path(model_path).stem
        try:
            self.session = ort.InferenceSession(
                str(model_path), _session_options(), providers=["CPUExecutionProvider"]
            )
        except Exception as e:
            raise ValueError("Not a valid ONNX model") from e

        inputs = self.session.get_inputs()
        shape = inputs[0].shape
        self._input_type = inputs[0].type
        meta = self.session.get_modelmeta().custom_metadata_map
        if BGR_INPUT.items() <= meta.items():
            types, channels, sizes = ("tensor(uint8)", "tensor(int8)"), shape[3:], shape[1:3]
        else:
            types, channels, sizes = ("tensor(float)",), shape[1:2], shape[2:]
        if len(inputs) != 1 or len(shape) != 4 or channels != [3] or self._input_type not in types:
            raise ValueError(
                f"Cannot read model input {shape} {self._input_type}. {SUPPORTED_MODELS}"
            )
        self.input_name = inputs[0].name
        # Models of any size have names in place of numbers, and their best size in "imgsz".
        self.any_size = not any(isinstance(n, int) for n in sizes)
        best = ast.literal_eval(meta.get("imgsz", "")) if self.any_size and "imgsz" in meta else (640, 640)
        self.input_h, self.input_w = (n if isinstance(n, int) else b for n, b in zip(sizes, best, strict=True))

        # Run once: exported shapes are not always written in the file.
        blank = np.zeros((self.input_h, self.input_w, 3), dtype=np.uint8)
        try:
            outputs = self.run(blank)
        except Exception as e:
            raise ValueError(f"The model does not run: {e}") from e

        out_shape = np.shape(outputs[0])
        if len(outputs) != 1 or len(out_shape) != 3 or not 5 <= out_shape[1] < out_shape[2]:
            shapes = ", ".join(str(list(np.shape(o))) for o in outputs)
            raise ValueError(f"Cannot read model output {shapes}. {SUPPORTED_MODELS}")
        self.names = self._read_names(out_shape[1] - 4)

    def _read_names(self, num_classes: int) -> dict[int, str]:
        """Class names stored in the model, or COCO names, or class_0, class_1, ..."""
        meta = self.session.get_modelmeta().custom_metadata_map
        if meta.get("task", "detect") != "detect":
            raise ValueError(f"This is a '{meta['task']}' model. {SUPPORTED_MODELS}")

        if "names" in meta:
            try:
                names = ast.literal_eval(meta["names"])
                names = dict(names if isinstance(names, dict) else enumerate(names))
                names = {int(k): str(v) for k, v in names.items()}
            except (ValueError, SyntaxError, TypeError) as e:
                raise ValueError("Cannot read the class names in the model.") from e
            if set(names) != set(range(num_classes)):
                raise ValueError(
                    f"The model has {len(names)} class names, but its output has "
                    f"{num_classes} classes. {SUPPORTED_MODELS}"
                )
            return names
        if num_classes == len(COCO_NAMES):
            return dict(enumerate(COCO_NAMES))
        return {i: f"class_{i}" for i in range(num_classes)}

    def run(self, picture: np.ndarray) -> list[np.ndarray]:
        """The raw output for a BGR picture that has the size of the model input."""
        if self._input_type == "tensor(float)":
            blob = cv2.dnn.blobFromImage(picture, 1 / 255, swapRB=True)
        elif self._input_type == "tensor(int8)":
            blob = (picture ^ 128).view(np.int8)[None]  # 0 to 255 becomes -128 to 127
        else:
            blob = np.ascontiguousarray(picture)[None]
        return self.session.run(None, {self.input_name: blob})

    def detect(
        self,
        frame: np.ndarray,
        conf: float = DEFAULT_CONFIDENCE,
        classes: list[int] | None = None,
    ) -> np.ndarray:
        """
        Find objects in a BGR frame. An empty or missing class list means all classes.
        Returns rows of x1, y1, x2, y2, confidence, class.
        """
        picture, scale, pad_x, pad_y = self.prepare(frame)
        areas = [(0, 0, picture.shape[1], picture.shape[0])]
        found = self.look(picture, areas, conf, classes)
        found[:, :4] = (found[:, :4] - [pad_x, pad_y, pad_x, pad_y]) / scale
        return found

    def prepare(self, frame: np.ndarray) -> tuple[np.ndarray, float, int, int]:
        """Shrink a frame to the size of the model. Returns (picture, scale, pad_x, pad_y)."""
        width, height = self.input_w, self.input_h
        if self.any_size:  # no empty borders
            h, w = frame.shape[:2]
            scale = min(width / w, height / h)
            width, height = (-(-int(n * scale) // 32) * 32 for n in (w, h))
        return letterbox(frame, width, height)

    def look(self, picture, areas, conf, classes=None) -> np.ndarray:
        """Find objects in some areas of a picture. Boxes are in pixels of the picture."""
        start = time.perf_counter()
        outputs = []
        for x1, y1, x2, y2 in areas:
            output = self.run(picture[y1:y2, x1:x2])[0][0]
            output = output[:, output[4:].max(axis=0) >= conf]
            left, top = output[:2] - output[2:4] / 2
            right, bottom = output[:2] + output[2:4] / 2
            # An object that is cut by the edge of the area is not in its right place.
            whole = (
                ((left > CUT) | (x1 == 0))
                & ((top > CUT) | (y1 == 0))
                & ((right < x2 - x1 - CUT) | (x2 == picture.shape[1]))
                & ((bottom < y2 - y1 - CUT) | (y2 == picture.shape[0]))
            )
            output = output[:, whole]
            output[0] += x1
            output[1] += y1
            outputs.append(output)
        detections = self._decode(np.concatenate(outputs, axis=1), 1, 0, 0, conf, classes)
        metrics_collector.record_detection(
            (time.perf_counter() - start) * 1000, len(detections), self.model_name
        )
        return detections

    @staticmethod
    def _decode(output, scale, pad_x, pad_y, conf, classes) -> np.ndarray:
        """Turn the (4 + classes, N) raw output into boxes in frame pixels."""
        if not output.shape[1]:
            return np.empty((0, 6), dtype=np.float32)
        scores = output[4:].max(axis=0)
        found = np.flatnonzero(scores >= conf)  # few, so the rest is fast
        class_ids = output[4:, found].argmax(axis=0)
        if classes:
            wanted = np.isin(class_ids, classes)
            found, class_ids = found[wanted], class_ids[wanted]
        if not len(found):
            return np.empty((0, 6), dtype=np.float32)

        boxes, scores = output[:4, found].T, scores[found]
        xywh = np.concatenate([boxes[:, :2] - boxes[:, 2:] / 2, boxes[:, 2:]], axis=1)
        keep = np.asarray(
            cv2.dnn.NMSBoxes(xywh.tolist(), scores.tolist(), 0.0, IOU_THRESHOLD), dtype=int
        ).reshape(-1)

        xyxy = np.concatenate([xywh[keep, :2], xywh[keep, :2] + xywh[keep, 2:]], axis=1)
        xyxy = (xyxy - [pad_x, pad_y, pad_x, pad_y]) / scale
        return np.column_stack([xyxy, scores[keep], class_ids[keep]])


# ── Loaded models ────────────────────────────────────────────────

_detectors: dict[str, OnnxDetector] = {}
_load_lock = threading.Lock()


def model_path(model_name: str) -> Path:
    """Path of a model file. Raises ValueError for names that could leave the folder."""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", model_name):
        raise ValueError(f"Invalid model name: {model_name!r}")
    return settings.models_dir / f"{model_name}.onnx"


def get_detector(model_name: str) -> OnnxDetector:
    """Load a model once and share it."""
    with _load_lock:
        if model_name not in _detectors:
            path = model_path(model_name)
            if not path.exists():
                raise FileNotFoundError(
                    f"Model '{model_name}' is not installed. Get it from Settings > Models."
                )
            _detectors[model_name] = OnnxDetector(path)
        return _detectors[model_name]


def forget_detector(model_name: str) -> None:
    """Drop a deleted model from memory."""
    with _load_lock:
        _detectors.pop(model_name, None)
