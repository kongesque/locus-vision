"""
Make a small and fast INT8 copy of a YOLOv8, YOLO11 or YOLO26 ONNX model.

    pip install -r requirements-dev.txt
    python scripts/quantize_model.py yolo26n.onnx photos/ yolo26n-int8.onnx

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
from onnx import numpy_helper
from onnxruntime.quantization import CalibrationMethod, QuantFormat, QuantType, quantize_static
from onnxruntime.quantization.calibrate import TensorData, TensorsData, save_tensors_data
from onnxruntime.quantization.shape_inference import quant_pre_process

from services.onnx_detector import OnnxDetector, letterbox

BOX_LAYER = re.compile(r"/cv2\.\d/cv2\.\d\.2/Conv$")  # last convolution of the box branch
SCORE_LAYER = re.compile(r"/cv3\.\d/cv3\.\d\.2/Conv$")  # last one of the class branch


def measure(
    model: onnx.ModelProto, photos: list[Path], detector: OnnxDetector
) -> tuple[dict, dict]:
    """
    Run the FP32 model on the photos. Returns the (low, high) range of every tensor, and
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
        blob = letterbox(cv2.imread(str(path)), detector.input_w, detector.input_h)[0]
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

    for node in model.graph.node:
        source = made_by.get(node.input[0]) if node.input else None
        if node.op_type == "Sigmoid" and source is not None and source.op_type == "Conv":
            clip(node.input[0], low=-8)  # SiLU(-8) is almost 0
        elif SCORE_LAYER.search(node.name):
            clip(node.output[0], low=-10)  # a score of 0.00005
            clip(node.input[0], high=64)
            for name in source.input:
                clip(name, high=64)


def nodes_to_keep(model: onnx.ModelProto) -> list[str]:
    """
    Nodes that stay FP32: attention, the last box layers, and the end of the head. The end
    joins box sizes (0 to 640) with scores (0 to 1). On one INT8 scale all scores become 0.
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
        return "/attn/" in node.name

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
        limits, means = measure(original, photos, OnnxDetector(args.model))
        clip_ranges(original, limits)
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
            # Unsigned weights around 128. Signed ones overflow on x86 CPUs without VNNI.
            weight_type=QuantType.QUInt8,
            activation_type=QuantType.QUInt8,
            nodes_to_exclude=nodes_to_keep(original),
            extra_options={"WeightSymmetric": True},
        )
    model = onnx.load(args.output)
    correct_biases(model, original, means)
    onnx.save(model, args.output)
    OnnxDetector(args.output)
    print(f"{args.output}: {args.output.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
