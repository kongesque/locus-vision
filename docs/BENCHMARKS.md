# Benchmarks

## Raspberry Pi 5 (8 GB)

Time for one 1280×720 frame, with motion check, detection, tracking and counting. Measured for 15 seconds per model with ONNX Runtime 1.32.0 on Raspberry Pi OS (Debian 13).

| Model                |  FPS |   Median | 99% of frames |
| -------------------- | ---: | -------: | ------------: |
| yolo26s-480x288-int8 | 17.6 |  57.0 ms |       57.5 ms |
| yolo26s-640x384-int8 | 10.1 |  99.4 ms |      100.3 ms |
| yolo26s-int8         |  6.1 | 162.7 ms |      163.8 ms |
| yolo26m-int8         |  2.7 | 364.0 ms |      366.4 ms |

The app uses three of the four cores for detection, so one is left for the cameras and the web app. All four would be 4% faster and use 40% more CPU.

## Measure it yourself

This tests all installed models. Stop the app first.

```sh
cd backend
.venv/bin/python scripts/benchmark.py
```
