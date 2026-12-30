import sys

import cv2
import numpy as np
import onnx
import onnxruntime as ort
import pytest
from onnx import TensorProto, helper, numpy_helper

from scripts import quantize_model
from services.onnx_detector import OnnxDetector


def make_yolo(path):
    """A tiny network with layer names like a YOLO export: boxes up to 640, scores up to 1."""
    rng = np.random.default_rng(1)
    values, nodes = [], []

    def add(op, name, inputs, **attributes):
        nodes.append(helper.make_node(op, inputs, [name], name, **attributes))
        return name

    def conv(name, source, inputs, outputs, bias=0.0, **attributes):
        size = attributes.get("kernel_shape", [1, 1])
        weight = rng.normal(0, 0.5, (outputs, inputs, *size)).astype(np.float32)
        values.append(numpy_helper.from_array(weight, name + ".w"))
        values.append(numpy_helper.from_array(np.full(outputs, bias, np.float32), name + ".b"))
        return add("Conv", name, [source, name + ".w", name + ".b"], **attributes)

    values.append(numpy_helper.from_array(np.float32(100), "stride"))
    values.append(numpy_helper.from_array(np.array([1, 6, -1]), "flat"))
    x = conv("/model.0/conv/Conv", "images", 3, 8, kernel_shape=[8, 8], strides=[8, 8])
    x = add("Mul", "/model.0/act/Mul", [x, add("Sigmoid", "/model.0/act/Sigmoid", [x])])
    boxes = conv("/model.1/cv2.0/cv2.0.2/Conv", x, 8, 4, 2.0)
    boxes = add("Mul", "/model.1/Mul", [boxes, "stride"])
    y = conv("/model.1/cv3.0/cv3.0.1/conv/Conv", x, 8, 8)
    y = add(
        "Mul",
        "/model.1/cv3.0/cv3.0.1/act/Mul",
        [y, add("Sigmoid", "/model.1/cv3.0/cv3.0.1/act/Sigmoid", [y])],
    )
    scores = add("Sigmoid", "/model.1/Sigmoid", [conv("/model.1/cv3.0/cv3.0.2/Conv", y, 8, 2)])
    add("Reshape", "output", [add("Concat", "/model.1/Concat", [boxes, scores], axis=1), "flat"])

    graph = helper.make_graph(
        nodes,
        "yolo",
        [helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, 64, 64])],
        [helper.make_tensor_value_info("output", TensorProto.FLOAT, [1, 6, 64])],
        values,
    )
    onnx.save(
        helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8), path
    )


def test_int8_model_gives_the_same_boxes_and_scores(tmp_path, monkeypatch):
    photos = tmp_path / "photos"
    photos.mkdir()
    rng = np.random.default_rng(2)
    for i in range(8):
        photo = cv2.resize(rng.integers(0, 255, (9, 9, 3), dtype=np.uint8), (64, 64))
        cv2.imwrite(str(photos / f"{i}.png"), photo)

    source, result = tmp_path / "yolo.onnx", tmp_path / "yolo-int8.onnx"
    for_arm = tmp_path / "yolo-int8-arm.onnx"
    make_yolo(source)
    monkeypatch.setattr(sys, "argv", ["quantize_model.py", str(source), str(photos), str(result)])
    quantize_model.main()

    photo[:, :, 0] //= 4  # so that red and blue are not the same
    before = OnnxDetector(source).run(photo)[0][0]
    assert before[4:].std() > 0.05
    for path, kind in ((result, TensorProto.UINT8), (for_arm, TensorProto.INT8)):
        after = OnnxDetector(path).run(photo)[0][0]
        np.testing.assert_allclose(after[4:], before[4:], atol=0.05)
        np.testing.assert_allclose(after[:4], before[:4], atol=15)
        weights = [w for w in onnx.load(path).graph.initializer if w.name.endswith("w_quantized")]
        assert weights and all(w.data_type == kind for w in weights)


@pytest.mark.parametrize("size", [(4, 6), ("height", "width")])
def test_faster_nodes_give_the_same_result(size):
    rng = np.random.default_rng(3)
    x = rng.random((1, 8, 4, 6), dtype=np.float32)
    nodes = [
        helper.make_node("Split", ["x", "sizes"], ["unused", "half"], "split", axis=1),
        helper.make_node("Resize", ["half", "", "scales"], ["y"], "resize", mode="nearest"),
    ]
    values = [
        numpy_helper.from_array(np.array([3, 5]), "sizes"),
        numpy_helper.from_array(np.array([1, 1, 2, 2], np.float32), "scales"),
    ]
    shapes = {"x": (1, 8, *size), "y": (1, 5, None, None), "half": (1, 5, *size)}
    x_info, y_info, half_info = (
        helper.make_tensor_value_info(name, TensorProto.FLOAT, shape)
        for name, shape in shapes.items()
    )
    graph = helper.make_graph(nodes, "g", [x_info], [y_info], values, value_info=[half_info])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8)

    def run() -> np.ndarray:
        return ort.InferenceSession(model.SerializeToString()).run(None, {"x": x})[0]

    before = run()
    quantize_model.use_faster_nodes(model)
    assert {"Slice", "Tile"} < {n.op_type for n in model.graph.node}
    assert not {"Split", "Resize"} & {n.op_type for n in model.graph.node}
    np.testing.assert_array_equal(run(), before)
