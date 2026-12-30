"""
Make a small and fast INT8 copy of a YOLOv8, YOLO11 or YOLO26 ONNX model.

    pip install -r requirements-dev.txt
    python scripts/quantize_model.py yolo26n.onnx photos/ yolo26n-int8.onnx

This writes two files: yolo26n-int8.onnx, and yolo26n-int8-arm.onnx for ARM processors
such as the Raspberry Pi. They give the same results, but each is slow on the other kind.

`photos` should hold 100 to 200 pictures like the ones the model will see. Check the
result on other pictures before you use it.
"""

import argparse
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper
from onnxruntime.quantization import CalibrationMethod, QuantFormat, QuantType, quantize_static
from onnxruntime.quantization.calibrate import TensorData, TensorsData, save_tensors_data
from onnxruntime.quantization.shape_inference import quant_pre_process

from services.onnx_detector import BGR_INPUT, OnnxDetector, letterbox

BOX_LAYER = re.compile(r"/cv2\.\d/cv2\.\d\.2/Conv$")  # last convolution of the box branch
SCORE_LAYER = re.compile(r"/cv3\.\d/cv3\.\d\.2/Conv$")  # last one of the class branch
# Nodes that only move values, or pick some of them
MOVES = {"MaxPool", "Reshape", "Resize", "Slice", "Split", "Tile", "Transpose", "Unsqueeze"}


def use_faster_nodes(model: onnx.ModelProto) -> None:
    """Replace nodes that are slow in ONNX Runtime. The result stays the same."""
    graph = model.graph
    values = {i.name: numpy_helper.to_array(i) for i in graph.initializer}
    used = {name for node in graph.node for name in node.input}
    nodes: list[onnx.NodeProto] = []

    def add(
        op: str, node: onnx.NodeProto, source: str, *others: list | str, to="", **attributes
    ) -> str:
        """
        Add a node in place of `node`. The other inputs are numbers or names.
        Returns the name of its output, `to` for the last.
        """
        name = f"{node.name}/{len(nodes)}"
        inputs = []
        for i, other in enumerate(others):
            if not isinstance(other, str):
                other = numpy_helper.from_array(np.array(other, np.int64), f"{name}/{i}")
                graph.initializer.append(other)
                other = other.name
            inputs.append(other)
        nodes.append(helper.make_node(op, [source, *inputs], [to or name], name, **attributes))
        return to or name

    for node in graph.node:
        source, result = node.input[0], node.output[-1]
        if node.op_type == "Split" and len(node.output) == 2 and node.output[0] not in used:
            first, second = (int(size) for size in values[node.input[1]])
            axis = node.attribute[0].i
            add("Slice", node, source, [first], [first + second], [axis], to=result)
        elif node.op_type == "Resize" and list(values.get(node.input[2], [])) == [1, 1, 2, 2]:
            x = add("Transpose", node, source, perm=[0, 2, 3, 1])
            shape = add("Mul", node, add("Shape", node, x), [1, 2, 2, 1])
            x = add("Unsqueeze", node, x, [2, 4])
            x = add("Tile", node, x, [1, 1, 2, 1, 2, 1])
            x = add("Reshape", node, x, shape)
            add("Transpose", node, x, to=result, perm=[0, 3, 1, 2])
        else:
            nodes.append(node)
    del graph.node[:]
    graph.node.extend(nodes)
    used = {name for node in nodes for name in node.input}
    for value in [v for v in graph.initializer if v.name not in used]:
        graph.initializer.remove(value)


def expect_bgr(model: onnx.ModelProto) -> None:
    """Swap red and blue in the first convolution, for pictures as OpenCV reads them."""
    first = next(n for n in model.graph.node if model.graph.input[0].name in n.input)
    weight = next(i for i in model.graph.initializer if i.name == first.input[1])
    swapped = numpy_helper.to_array(weight)[:, ::-1].copy()
    weight.CopyFrom(numpy_helper.from_array(swapped, weight.name))


def measure(
    model: onnx.ModelProto, photos: list[Path], detector: OnnxDetector
) -> tuple[dict, dict]:
    """
    Run the FP32 model on the BGR photos. Returns the (low, high) range of every tensor, and
    the mean of each channel for the inputs of convolutions.
    """
    floats = {v.name for v in model.graph.value_info if v.type.tensor_type.elem_type == 1}
    names = [o for n in model.graph.node for o in n.output if o in floats]
    probe = onnx.ModelProto.FromString(model.SerializeToString())
    probe.graph.output.extend(onnx.helper.make_tensor_value_info(n, 1, None) for n in names)
    options = ort.SessionOptions()
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    session = ort.InferenceSession(probe.SerializeToString(), options, ["CPUExecutionProvider"])

    conv_inputs = {n.input[0] for n in model.graph.node if n.op_type == "Conv"}
    ranges: dict[str, list] = {}
    means: dict[str, list] = {}
    for path in photos:
        picture = letterbox(cv2.imread(str(path)), detector.input_w, detector.input_h)[0]
        blob = cv2.dnn.blobFromImage(picture, 1 / 255)
        values = session.run(names, {detector.input_name: blob})
        for name, x in zip([detector.input_name, *names], [blob, *values]):
            ranges.setdefault(name, []).append((x.min(), x.max()))
            if name in conv_inputs:
                means.setdefault(name, []).append(x.mean(axis=(0, 2, 3)))

    # Not the most extreme photos: a wide range makes the INT8 steps too coarse.
    limits = {
        n: (np.percentile([r[0] for r in v], 20), np.percentile([r[1] for r in v], 80))
        for n, v in ranges.items()
    }
    return limits, {n: np.mean(v, axis=0) for n, v in means.items()}


def clip_ranges(model: onnx.ModelProto, limits: dict) -> None:
    """Do not spend INT8 steps on values that make no difference in the end."""
    made_by = {o: n for n in model.graph.node for o in n.output}

    def clip(name: str, low: float = -np.inf, high: float = np.inf) -> None:
        limits[name] = (max(limits[name][0], low), min(limits[name][1], high))

    limits[model.graph.input[0].name] = (0, 1)  # so that a step is one step of a pixel
    for node in model.graph.node:
        source = made_by.get(node.input[0]) if node.input else None
        if node.op_type == "Sigmoid" and source is not None and source.op_type == "Conv":
            clip(node.input[0], low=-8)  # SiLU(-8) is almost 0
        elif SCORE_LAYER.search(node.name):
            clip(node.output[0], low=-10)  # a score of 0.00005
            clip(node.input[0], high=64)
            for name in source.input:
                clip(name, high=64)


def share_ranges(model: onnx.ModelProto, limits: dict, skip: list[str]) -> None:
    """Values with the same INT8 steps can be moved and joined without calculating them again."""
    groups = []
    for node in model.graph.node:
        names = [n for n in (*node.input, *node.output) if n in limits]
        if node.name in skip or not names:
            continue
        widths = [limits[n][1] - limits[n][0] for n in names]
        # Steps for a much wider range would be too coarse.
        if node.op_type in MOVES or (node.op_type == "Concat" and max(widths) < 2.5 * min(widths)):
            groups.append(names)
    before = None
    while before != limits:
        before = dict(limits)
        for names in groups:
            shared = min(limits[n][0] for n in names), max(limits[n][1] for n in names)
            limits.update(dict.fromkeys(names, shared))


def nodes_to_keep(model: onnx.ModelProto) -> list[str]:
    """
    Nodes that stay FP32: the calculation of attention, the last box layers, and the end of
    the head. The end joins box sizes (0 to 640) with scores (0 to 1). On one INT8 scale all
    scores become 0.
    """
    head = next(
        n.name[: m.start() + 1] for n in model.graph.node if (m := SCORE_LAYER.search(n.name))
    )

    def keep(node: onnx.NodeProto) -> bool:
        if node.name.startswith(head):
            in_branch = "/act/" in node.name or (
                node.op_type == "Conv" and "/dfl/" not in node.name
            )
            return not in_branch or bool(BOX_LAYER.search(node.name))
        return "/attn/" in node.name and (node.op_type != "Conv" or "/pe/" in node.name)

    return [n.name for n in model.graph.node if keep(n)]


def correct_biases(model: onnx.ModelProto, original: onnx.ModelProto, means: dict) -> None:
    """Rounded weights shift the mean output of a convolution. Move its bias back."""
    values = {i.name: i for i in model.graph.initializer}
    weights = {i.name: i for i in original.graph.initializer}
    before = {n.name: n for n in original.graph.node}
    made_by = {o: n for n in model.graph.node for o in n.output}

    def read(name: str) -> np.ndarray:
        return numpy_helper.to_array(values[name]).astype(np.float64)

    for node in model.graph.node:
        if node.op_type != "Conv" or len(node.input) < 3 or node.input[1] not in made_by:
            continue
        weight, scale, zero = (read(n).T for n in made_by[node.input[1]].input)
        old = before[node.name]
        error = (weight - zero) * scale - numpy_helper.to_array(weights[old.input[1]]).T
        error = error.sum(axis=(0, 1)).T  # output channels x input channels of the group

        mean = means[old.input[0]].reshape(-1, error.shape[1])
        group = np.arange(len(error)) * len(mean) // len(error)
        shift = (error * mean[group]).sum(axis=1)

        bias, bias_scale = made_by[node.input[2]].input[:2]
        fixed = np.round(read(bias) - shift / read(bias_scale)).astype(np.int32)
        values[bias].CopyFrom(numpy_helper.from_array(fixed, bias))


def take_pixels(model: onnx.ModelProto) -> None:
    """Read the picture as OpenCV has it: BGR bytes, height x width x 3."""
    image = model.graph.input[0]
    _, channels, height, width = (d.dim_value for d in image.type.tensor_type.shape.dim)
    first = next(n for n in model.graph.node if image.name in n.input)  # float to INT8
    first.CopyFrom(
        helper.make_node("Transpose", [image.name], first.output, "pixels", perm=[0, 3, 1, 2])
    )
    shape = [1, height or None, width or None, channels]
    image.CopyFrom(helper.make_tensor_value_info(image.name, TensorProto.UINT8, shape))
    helper.set_model_props(model, {p.key: p.value for p in model.metadata_props} | BGR_INPUT)


def make_signed(model: onnx.ModelProto) -> None:
    """Change 0 to 255 into -128 to 127 everywhere. The result stays the same."""
    for value in model.graph.initializer:
        if value.data_type == TensorProto.UINT8:
            signed = numpy_helper.to_array(value).astype(np.int16) - 128
            value.CopyFrom(numpy_helper.from_array(np.asarray(signed, np.int8), value.name))
    model.graph.input[0].type.tensor_type.elem_type = TensorProto.INT8
    del model.graph.value_info[:]  # has the old types


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("model", type=Path)
    parser.add_argument("photos", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    photos = sorted(
        p for p in args.photos.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")
    )

    with tempfile.TemporaryDirectory() as folder:
        prepared, ranges = Path(folder) / "prepared.onnx", Path(folder) / "ranges.json"
        quant_pre_process(str(args.model), str(prepared), skip_symbolic_shape=True)
        original = onnx.load(prepared)
        use_faster_nodes(original)
        expect_bgr(original)
        original = onnx.shape_inference.infer_shapes(original)
        onnx.save(original, prepared)
        limits, means = measure(original, photos, OnnxDetector(args.model))
        clip_ranges(original, limits)
        keep = nodes_to_keep(original)
        share_ranges(original, limits, keep)
        data = {
            n: TensorData(lowest=np.float32(a), highest=np.float32(b))
            for n, (a, b) in limits.items()
        }
        save_tensors_data(TensorsData(CalibrationMethod.MinMax, data), ranges)
        quantize_static(
            str(prepared),
            str(args.output),
            None,
            calibration_cache_path=ranges,
            quant_format=QuantFormat.QDQ,
            per_channel=True,
            op_types_to_quantize=list({n.op_type for n in original.graph.node}),
            # Unsigned weights around 128. Signed ones overflow on x86 CPUs without VNNI.
            weight_type=QuantType.QUInt8,
            activation_type=QuantType.QUInt8,
            nodes_to_exclude=keep,
            extra_options={"WeightSymmetric": True},
        )
    model = onnx.load(args.output)
    correct_biases(model, original, means)
    take_pixels(model)
    onnx.save(model, args.output)
    make_signed(model)
    arm = args.output.with_stem(args.output.stem + "-arm")
    onnx.save(model, arm)
    for path in (args.output, arm):
        OnnxDetector(path)
        print(f"{path}: {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
