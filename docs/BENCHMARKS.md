# Benchmarks

Model speed only, at 640×640. Each model ran for 15 seconds. Live video is slower, because decoding, tracking and analytics also take time.

## Apple M5 (16 GB)

FP32, CoreML, ONNX Runtime 1.24.2.

| Model   | Size  | FPS | Median latency | p99 latency |
| ------- | ----- | --- | -------------- | ----------- |
| YOLO11n | 10 MB | 200 | 5.0 ms         | 6.6 ms      |
| YOLO11s | 36 MB | 118 | 8.5 ms         | 9.9 ms      |
| YOLO11m | 77 MB | 62  | 16.1 ms        | 19.4 ms     |

## Raspberry Pi 5 (8 GB), CPU

ONNX Runtime 1.24.4. INT8 is static quantization with QDQ nodes.

| Model   | Precision | Size  | FPS | Median latency | p99 latency |
| ------- | --------- | ----- | --- | -------------- | ----------- |
| YOLO11n | FP32      | 10 MB | 5   | 188.9 ms       | 275.5 ms    |
| YOLO11n | INT8      | 3 MB  | 14  | 69.9 ms        | 93.7 ms     |

The INT8 file in the current release is fast but finds nothing, so use FP32.

The Apple M5 and Pi CPU runs had a 3 second warmup and a 2 second pause between models. FPS comes from the median latency.

## Raspberry Pi 5 with Hailo-8L (13 TOPS)

**The app cannot run these models yet.** The numbers come from Hailo's own tool, `hailortcli benchmark`, in streaming mode with HailoRT 4.23.0. They include data transfer to the chip, but not resizing, box filtering or tracking.

| Model              | Size  | FPS | Hardware latency |
| ------------------ | ----- | --- | ---------------- |
| YOLOv6n            | 14 MB | 355 | 7.0 ms           |
| YOLOv5n-seg        | 7 MB  | 65  | 14.2 ms          |
| YOLOv5s-personface | 26 MB | 64  | 13.7 ms          |
| YOLOX-s            | 21 MB | 61  | 14.8 ms          |
| YOLOv8s            | 35 MB | 59  | 13.1 ms          |
| YOLOv8s-pose       | 23 MB | 51  | 18.9 ms          |

The models come from the Hailo model zoo, which had no YOLO11 files when this was measured.

## Measure it yourself

```sh
# CPU or CoreML. Tests the YOLO11n, s and m files in backend/data/models
cd backend && source .venv/bin/activate
python scripts/benchmark_inference.py

# Hailo
hailortcli benchmark /usr/share/hailo-models/<model>.hef
```
