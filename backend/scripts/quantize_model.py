"""
Make a small and fast INT8 copy of a YOLOv8 or YOLO11 ONNX model.

    pip install -r requirements-dev.txt
    python scripts/quantize_model.py yolo11n.onnx photos/ yolo11n-int8.onnx

`photos` should hold 50 or more pictures like the ones the model will see. Check the
result on other pictures before you use it.
"""

import argparse
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import onnx
from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
from onnxruntime.quantization.shape_inference import quant_pre_process

from services.onnx_detector import OnnxDetector, letterbox


class Photos(CalibrationDataReader):
    def __init__(self, folder: Path, detector: OnnxDetector):
        self.detector = detector
        self.paths = iter(
            sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
        )

    def get_next(self) -> dict | None:
        path = next(self.paths, None)
        if path is None:
            return None
        blob = letterbox(cv2.imread(str(path)), self.detector.input_w, self.detector.input_h)[0]
        return {self.detector.input_name: blob}


def nodes_to_keep(model: onnx.ModelProto) -> list[str]:
    """
    Nodes that stay FP32: all of the detection head but its convolutions. The head joins
    box sizes (0 to 640) with scores (0 to 1). On one INT8 scale all scores become 0.
    """
    layers = [int(m[1]) for n in model.graph.node if (m := re.match(r"/model\.(\d+)/", n.name))]
    head = f"/model.{max(layers)}/"
    return [
        n.name
        for n in model.graph.node
        if n.name.startswith(head) and (n.op_type != "Conv" or "/dfl/" in n.name)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("model", type=Path)
    parser.add_argument("photos", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as folder:
        prepared = Path(folder) / "prepared.onnx"
        quant_pre_process(str(args.model), str(prepared), skip_symbolic_shape=True)
        quantize_static(
            str(prepared),
            str(args.output),
            Photos(args.photos, OnnxDetector(args.model)),
            quant_format=QuantFormat.QDQ,
            per_channel=True,
            reduce_range=True,  # older x86 CPUs overflow without it
            weight_type=QuantType.QInt8,
            activation_type=QuantType.QUInt8,
            nodes_to_exclude=nodes_to_keep(onnx.load(prepared)),
        )
    OnnxDetector(args.output)
    print(f"{args.output}: {args.output.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
