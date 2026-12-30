# Models

The app comes without a model. Add one in **Settings > Models**.

## Ready to use

Small models are fast, large models find more. INT8 models are smaller and faster than the normal (FP32) ones and find almost as much. On a Raspberry Pi 5, use Nano or Small INT8.

| Model        |   Size | Found objects |
| ------------ | -----: | ------------: |
| yolo11n-int8 |   3 MB |          53 % |
| yolo11s-int8 |  10 MB |          59 % |
| yolo11m-int8 |  21 MB |          60 % |
| yolo11n      |  11 MB |          52 % |
| yolo11s      |  38 MB |          62 % |
| yolo11m      |  81 MB |          63 % |
| yolo11l      | 102 MB |             - |
| yolo11x      | 228 MB |             - |
| yolov8n      |  13 MB |             - |
| yolov8s      |  45 MB |             - |

If you downloaded a file ending in `_int8` before, delete it in **Settings > Models**. Those files find nothing.

## Your own models

Upload an `.onnx` file with a YOLOv8 or YOLO11 detection model. Export it like this:

```sh
yolo export model=best.pt format=onnx
```

The app reads the class names from the file. It rejects files it cannot use, such as models with built-in NMS, YOLOv5, segmentation and FP16 models.

To make an INT8 version, see [quantize_model.py](../backend/scripts/quantize_model.py).

## Add a model to the release

For maintainers: upload the file and add it to `CATALOG` in [model_manager.py](../backend/services/model_manager.py).

```sh
gh release upload models-v1 <name>.onnx
```
