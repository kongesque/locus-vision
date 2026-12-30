import cv2
import numpy as np
import pytest
from conftest import make_model

from config import settings
from services.onnx_detector import OnnxDetector, get_detector, letterbox, model_path


def test_letterbox_keeps_the_shape_of_the_picture():
    frame = np.full((100, 200, 3), 255, dtype=np.uint8)
    picture, scale, pad_x, pad_y = letterbox(frame, 64, 64)
    assert picture.shape == (64, 64, 3)
    assert (scale, pad_x, pad_y) == (0.32, 0, 16)
    assert picture[32, 32, 0] == 255
    assert picture[0, 0, 0] == 114


def test_boxes_are_in_frame_pixels(tmp_path):
    boxes = [(32, 32, 16, 16, 1), (33, 32, 16, 16, 1), (10, 20, 4, 4, 0)]
    detector = OnnxDetector(make_model(tmp_path / "m.onnx", boxes=boxes))
    frame = np.zeros((128, 256, 3), dtype=np.uint8)  # scale 1/4, 16 px of padding above

    found = detector.detect(frame)
    assert len(found) == 2  # the second box overlaps the first
    car = found[found[:, 5] == 1][0]
    np.testing.assert_allclose(car, [96, 32, 160, 96, 0.9, 1], atol=1e-4)
    assert detector.detect(frame, classes=[0])[:, 5].tolist() == [0]
    assert detector.detect(frame, conf=0.95).shape == (0, 6)


def test_nms_suppresses_an_overlapping_box_with_a_different_class(tmp_path):
    detector = OnnxDetector(make_model(tmp_path / "m.onnx"))
    rows = np.array(
        [[40, 40, 22, 32, 0.95, 0.01], [41, 40, 22, 32, 0.01, 0.9], [85, 50, 12, 16, 0.01, 0.78]]
    )
    detector.run = lambda picture: [rows.T[None]]
    kept = detector.look(np.zeros((64, 128, 3), np.uint8), [(0, 0, 128, 64)], 0.1)
    assert kept[:, 5].tolist() == [0, 1]
    assert kept[:, 4].tolist() == [0.95, 0.78]


def test_only_the_best_class_of_a_box_counts():
    rows = np.array([[40, 40, 20, 20, 0.8, 0.6], [90, 90, 20, 20, 0.1, 0.7]])
    assert OnnxDetector._decode(rows.T, 0.5, [1])[:, 4].tolist() == [0.7]
    assert OnnxDetector._decode(rows.T, 0.5, [9]).shape == (0, 6)


def test_models_with_a_free_size(tmp_path):
    path = tmp_path / "m.onnx"
    detector = OnnxDetector(make_model(path, size=("height", "width"), best_size="[96, 160]"))
    assert detector.any_size and (detector.input_h, detector.input_w) == (96, 160)
    assert OnnxDetector(make_model(path, size=("height", "width"))).input_w == 640
    assert not OnnxDetector(make_model(path)).any_size


def test_picture_size(tmp_path):
    path = tmp_path / "m.onnx"
    detector = OnnxDetector(make_model(path, size=("height", "width"), best_size="[288, 480]"))
    wide, upright = np.zeros((108, 192, 3), np.uint8), np.zeros((192, 108, 3), np.uint8)
    assert detector.fit(wide)[0].shape == (288, 480, 3)
    assert detector.fit(upright)[0].shape == (480, 288, 3)
    assert detector.fit(wide, small_objects=True)[0].shape == (384, 640, 3)
    fixed = OnnxDetector(make_model(path, size=(96, 160)))
    assert fixed.fit(upright, small_objects=True)[0].shape == (96, 160, 3)


def test_boxes_at_the_edge_of_an_area_are_left_out(tmp_path):
    boxes = [(20, 32, 16, 16, 1), (58, 32, 12, 16, 1), (6, 32, 12, 16, 0)]
    path = make_model(tmp_path / "m.onnx", boxes=boxes, size=("height", "width"))
    detector = OnnxDetector(path)
    picture = np.zeros((128, 128, 3), dtype=np.uint8)
    # Two are cut on the left and right, but at x = 0 the picture itself ends.
    assert detector.look(picture, [(32, 32, 96, 96)], 0.5)[:, :4].tolist() == [[44, 56, 60, 72]]
    assert len(detector.look(picture, [(0, 0, 64, 64)], 0.5)) == 2


def test_class_names(tmp_path):
    path = tmp_path / "m.onnx"
    assert OnnxDetector(make_model(path, names="{0: 'cat', 1: 'dog'}")).names == {
        0: "cat",
        1: "dog",
    }
    assert OnnxDetector(make_model(path)).names == {0: "class_0", 1: "class_1"}
    assert OnnxDetector(make_model(path, classes=80, shape=(1, 84, 100))).names[79] == "toothbrush"


@pytest.mark.parametrize(
    "options",
    [
        {"shape": (1, 300, 6)},  # exported with nms=True
        {"shape": (1, 84, 6), "classes": 2},  # wrong way around
        {"shape": (1, 10)},
        {"names": "{0: 'cat'}"},
        {"names": "not a list"},
        {"task": "segment"},
    ],
)
def test_other_models_are_rejected(tmp_path, options):
    with pytest.raises(ValueError):
        OnnxDetector(make_model(tmp_path / "m.onnx", **options))


def test_broken_file_is_rejected(tmp_path):
    (tmp_path / "m.onnx").write_bytes(b"not a model")
    with pytest.raises(ValueError, match="Not a valid ONNX model"):
        OnnxDetector(tmp_path / "m.onnx")


def test_models_are_loaded_once(fake_model):
    assert get_detector(fake_model) is get_detector(fake_model)
    with pytest.raises(FileNotFoundError, match="not installed"):
        get_detector("missing")


@pytest.mark.parametrize("name", ["../secret", "a/b", "", "-x", ".hidden"])
def test_model_names_stay_in_the_folder(name):
    with pytest.raises(ValueError):
        model_path(name)
    assert model_path("yolo11n-int8") == settings.models_dir / "yolo11n-int8.onnx"


def test_real_model(real_model):
    detector = get_detector(real_model)
    assert detector.names[0] == "person" and len(detector.names) == 80
    assert (detector.input_w, detector.input_h) == (480, 288)
    noise = np.random.default_rng(42).integers(0, 255, (48, 64, 3), dtype=np.uint8)
    found = detector.detect(cv2.resize(noise, (640, 480)), conf=0.01)
    assert found.shape[1] == 6
    assert ((found[:, 4] >= 0.01) & (found[:, 4] <= 1)).all()
