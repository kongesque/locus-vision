"""
Measure how fast the installed models run on this computer.

    cd backend
    .venv/bin/python scripts/benchmark.py [model ...]
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np

from config import settings
from services.onnx_detector import get_detector

WARMUP_SECONDS = 2
SECONDS = 15


def make_frames() -> list[np.ndarray]:
    """1280 x 720 frames with moving shapes."""
    background = cv2.resize(
        np.random.default_rng(1).integers(0, 255, (9, 16, 3), dtype=np.uint8), (1280, 720)
    )
    frames = []
    for i in range(30):
        frame = background.copy()
        cv2.rectangle(frame, (i * 30, 200), (i * 30 + 150, 500), (0, 200, 0), -1)
        cv2.circle(frame, (1200 - i * 30, 360), 120, (200, 0, 200), -1)
        frames.append(frame)
    return frames


def measure(name: str, frames: list[np.ndarray], small_objects: bool) -> list[float]:
    """Milliseconds to look at a whole frame. A camera mostly looks at parts, which is faster."""
    detector = get_detector(name)
    times: list[float] = []
    end = time.perf_counter() + WARMUP_SECONDS
    warm = False
    i = 0
    while (now := time.perf_counter()) < end or not warm:
        if now >= end:
            warm, end, times = True, now + SECONDS, []
        detector.detect(frames[i % len(frames)], small_objects=small_objects)
        times.append((time.perf_counter() - now) * 1000)
        i += 1
    return times


def main() -> None:
    names = sys.argv[1:] or sorted(p.stem for p in settings.models_dir.glob("*.onnx"))
    if not names:
        sys.exit(f"No models in {settings.models_dir}")
    frames = make_frames()
    print("| Model | FPS | Median | 99% of frames |")
    print("| ----- | --- | ------ | ------------- |")
    for name, small in ((name, small) for name in names for small in (False, True)):
        if small and not get_detector(name).any_size:
            continue
        p50, p99 = np.percentile(measure(name, frames, small), [50, 99])
        label = f"{name}, small objects" if small else name
        print(f"| {label} | {1000 / p50:.1f} | {p50:.1f} ms | {p99:.1f} ms |", flush=True)


if __name__ == "__main__":
    main()
