# Models

The app comes without a model. Add one in **Settings > Models**.

## Ready to use

All of them are INT8 models, made for processors without a graphics card. The size is in the name: a smaller picture is faster, a larger one shows small objects better.

| Model                | Best for                                      | Accuracy | FPS on a Raspberry Pi 5 |
| -------------------- | --------------------------------------------- | -------: | ----------------------: |
| yolo26s-480x288-int8 | Most cameras. The default                     |     40.3 |                      23 |
| yolo26s-640x384-int8 | People and vehicles far away, and slow scenes |     43.3 |                      13 |
| yolo26s-int8         | Square or upright pictures                    |     45.2 |                       8 |
| yolo26m-int8         | The most detail, for example uploaded videos  |     49.7 |                       4 |

The accuracy is mAP 50-95 on COCO val2017, for the first two on photos cut to 16:9. YOLO11 Nano, the old default, gets 33.6 on those and 35.4 on the full photos, at 10 FPS. The FPS are for the detection alone.

Fast is often better than sharp. A model that sees more pictures per second loses fewer objects. On a video of a motorway, at the speed that a Raspberry Pi 5 had with older files, the default model got 85% of the line crossings right with one camera and 73% with two. The next one got 87% and 60%, and YOLO11 Nano 75% and 49%.

If you downloaded a file ending in `_int8` before, delete it in **Settings > Models**. Those files find nothing. Other models that you already have keep working.

## Your own models

Upload an `.onnx` file with a YOLOv8, YOLO11 or YOLO26 detection model. Export it like this:

```sh
yolo export model=best.pt format=onnx dynamic=True
```

For YOLO26, add `end2end=False`. With `dynamic=True` the app can look at a part of a picture, which saves a lot of work. Models with one fixed size work too. `imgsz=288,480` sets the size for a whole picture.

The app reads the class names from the file. It rejects files it cannot use, such as models with built-in NMS, YOLOv5, segmentation and FP16 models.

To make an INT8 version, see [quantize_model.py](../backend/scripts/quantize_model.py). It writes two files. Upload the one that ends in `-arm` if the app runs on a Raspberry Pi.

## Add a model to the release

For maintainers: upload both files and add the model to `CATALOG` in [model_manager.py](../backend/services/model_manager.py).

```sh
yolo export model=yolo26s.pt format=onnx imgsz=288,480 end2end=False dynamic=True
python scripts/quantize_model.py yolo26s.onnx photos/ <name>.onnx
gh release upload models-v2 <name>.onnx <name>-arm.onnx
```

The sizes of the ready models are `288,480`, `384,640` and `640`. The photos are 200 pictures of COCO train2017.
