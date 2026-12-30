# Benchmarks

## Raspberry Pi 5 (8 GB)

Time for one 1280×720 frame, with motion check, detection, tracking and counting. Measured for 15 seconds per model with ONNX Runtime 1.32.0 on Raspberry Pi OS (Debian 13).

| Model        |  FPS |    Median | 99% of frames |
| ------------ | ---: | --------: | ------------: |
| yolo11n-int8 | 10.5 |   95.0 ms |      108.6 ms |
| yolo11s-int8 |  5.8 |  173.0 ms |      173.9 ms |
| yolo11m-int8 |  2.7 |  370.3 ms |      379.4 ms |
| yolo11n      |  6.3 |  158.8 ms |      164.4 ms |
| yolo11s      |  2.5 |  393.4 ms |      451.6 ms |
| yolo11m      |  0.9 | 1074.7 ms |     1083.2 ms |

The app uses three of the four cores for detection, so one is left for the cameras and the web app. All four would be 4% faster and use 40% more CPU.

## Measure it yourself

This tests all installed models. Stop the app first.

```sh
cd backend
.venv/bin/python scripts/benchmark.py
```
