# Models

The app downloads **YOLO26 Small** from GitHub when it starts for the first time. It is one file of 10 MB, made for processors without a graphics card. Without internet, upload it in **Settings > Models**: get it from the [release](https://github.com/kongesque/locus-vision/releases/tag/yolo26s-int8) on another computer. A Raspberry Pi needs the file that ends in `-arm`. Rename it to `yolo26s-int8.onnx` first.

Each camera and video can use it in two ways:

| Setting                  | Accuracy | Small objects | FPS on a Raspberry Pi 5 |
| ------------------------ | -------: | ------------: | ----------------------: |
| Normal                   |     38.8 |          17.3 |                      24 |
| Small or distant objects |     42.8 |          23.9 |                      14 |

The accuracy is mAP 50-95 on the 5,000 photos of COCO val2017. YOLO11 Nano, the old default, gets 35.4 at 10 FPS. The FPS are for looking at whole pictures, without the rest of the app.

Fast is often better than sharp, because a model that sees more pictures per second loses fewer objects. So choose the second setting only when the objects are really small, and when you have few cameras. With one 1080p camera in a normal scene, the whole app then needs 134% of processor time and not 112%, of the 400% that a Pi 5 has. Upright pictures need no setting.

## Your own models

Upload an `.onnx` file with a YOLOv8, YOLO11 or YOLO26 detection model. Export it like this:

```sh
yolo export model=best.pt format=onnx dynamic=True
```

For YOLO26, add `end2end=False`. With `dynamic=True` the app can look at a part of a picture, which saves a lot of work, and the setting for small objects works. Models with one fixed size work too. `imgsz=288,480` sets the size for a whole picture.

The app reads the class names from the file. It rejects files it cannot use, such as models with built-in NMS, YOLOv5, segmentation and FP16 models.

To make an INT8 version, see [quantize_model.py](../backend/scripts/quantize_model.py). It writes two files. Upload the one that ends in `-arm` if the app runs on a Raspberry Pi.

## Make the released model

For maintainers. The list of models is `CATALOG` in [model_manager.py](../backend/services/model_manager.py).

```sh
yolo export model=yolo26s.pt format=onnx imgsz=288,480 end2end=False dynamic=True
python scripts/quantize_model.py yolo26s.onnx photos/ yolo26s-int8.onnx
gh release upload yolo26s-int8 yolo26s-int8.onnx yolo26s-int8-arm.onnx
sha256sum yolo26s-int8*.onnx  # for CATALOG
```

The photos are 200 pictures of COCO train2017.
