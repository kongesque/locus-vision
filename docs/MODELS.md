# Models

The app comes without a model. Add one in **Settings > Models**.

## Ready to use

Click **Download** next to a model to get the FP32 file. For FP16, get the file from the [models-v1 release](https://github.com/kongesque/locus-vision/releases/tag/models-v1) and drop it into **Upload Model**. Smaller models are faster, larger ones find more.

| Model   | FP32   | FP16   |
| ------- | ------ | ------ |
| yolo11n | 10 MB  | 5 MB   |
| yolo11s | 36 MB  | 18 MB  |
| yolo11m | 77 MB  | 39 MB  |
| yolo11l | 97 MB  | 49 MB  |
| yolo11x | 218 MB | 109 MB |
| yolov8n | 12 MB  | -      |
| yolov8s | 43 MB  | -      |

**Do not use the INT8 files for now.** They run, but find nothing.

Hailo `.hef` models can't be downloaded or run yet, even though the app lists them.

## Your own models

| File      | Notes                                                                                                                 |
| --------- | --------------------------------------------------------------------------------------------------------------------- |
| `.onnx`   | YOLOv8 and YOLO11 detection models. YOLOv5 and models with built-in NMS, such as YOLOv10, load but give wrong results |
| `.tflite` | Accepted, but less tested                                                                                             |
| `.pt`     | Converted to ONNX. Needs `ultralytics` on the server, which is not in the Docker image                                |

A model with classes other than the 80 in COCO still detects, but its labels may be wrong.

## Adding a model to the release

For maintainers, on a computer with `ultralytics` installed:

```sh
source backend/.venv/bin/activate
pip install ultralytics
python backend/scripts/export_model.py <model_name>
python backend/scripts/export_model.py <model_name> --half
gh release upload models-v1 backend/data/models/<file>.onnx
```

Then add the model and its `url` to `backend/model_catalog.json`.
