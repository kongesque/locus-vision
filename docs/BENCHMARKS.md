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

## Tracking and counting

With the default model and a 1080p stream on a Pi 5, the updated tracker delivered 13.6–13.8 FPS with one camera and 7.2–7.4 FPS per camera with two. Each camera had a live viewer.

We replayed the same detections through both trackers at fixed rates and with irregular gaps. A crossing matched when the line and direction agreed and the times were within 0.6 seconds. MOT17-04 and PETS09 were held out while tuning.

| Held-out replay | Line F1 before | Line F1 after | Repeated crossings by nearly still people |
| --------------- | -------------: | ------------: | ------------------------------------------ |
| 25 FPS          |          79.8% |         86.1% | 35 → 7                                     |
| 7.5 FPS         |          80.8% |         85.1% | 27 → 8                                     |
| Irregular gaps  |          82.2% |         84.5% | 17 → 7                                     |

F1 counts both missed and false crossings, and 100% is perfect. PETS09 was capped at its source rate of 7 FPS. At 7.5 FPS on the held-out clips, ID switches rose from 43 to 50 and matched zone entries fell from 46 to 44.

## Measure it yourself

This tests all installed models. Stop the app first.

```sh
cd backend
.venv/bin/python scripts/benchmark.py
```
