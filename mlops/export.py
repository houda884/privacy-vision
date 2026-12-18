"""Export ONNX et quantification INT8 statique (variantes comparées dans MLflow).

  python mlops/export.py --weights models/person_ft.pt --out-dir models/export
Produit : model_fp32.onnx et model_int8.onnx (calibrage sur images de params.yaml).
TensorRT / OpenVINO : `yolo export model=... format=engine|openvino int8=True data=...`.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import cv2
import numpy as np
import yaml


def preprocess(path: Path, size: int) -> np.ndarray:
    img = cv2.imread(str(path))
    h, w = img.shape[:2]
    r = size / max(h, w)
    img = cv2.resize(img, (int(w * r), int(h * r)))
    canvas = np.full((size, size, 3), 114, np.uint8)
    canvas[: img.shape[0], : img.shape[1]] = img
    x = canvas[:, :, ::-1].transpose(2, 0, 1).astype(np.float32) / 255.0
    return x[None]


def quantize_int8(src: Path, dst: Path, calib_dir: Path, size: int, n: int) -> None:
    from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
    import onnxruntime as ort

    name = ort.InferenceSession(str(src), providers=["CPUExecutionProvider"]).get_inputs()[0].name
    files = sorted(p for p in calib_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})[:n]
    if not files:
        raise SystemExit(f"aucune image de calibrage dans {calib_dir}")

    class Reader(CalibrationDataReader):
        def __init__(self) -> None:
            self.it = iter(files)

        def get_next(self):
            f = next(self.it, None)
            return None if f is None else {name: preprocess(f, size)}

    quantize_static(str(src), str(dst), Reader(), quant_format=QuantFormat.QDQ,
                    activation_type=QuantType.QUInt8, weight_type=QuantType.QInt8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--out-dir", default="models/export")
    ap.add_argument("--params", default="params.yaml")
    a = ap.parse_args()
    p = yaml.safe_load(Path(a.params).read_text())["export"]
    from ultralytics import YOLO

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    onnx = Path(YOLO(a.weights).export(format="onnx", imgsz=p["imgsz"], simplify=True, opset=12))
    fp32 = out / "model_fp32.onnx"
    shutil.copy(onnx, fp32)
    quantize_int8(fp32, out / "model_int8.onnx", Path(p["calib_dir"]), p["imgsz"], p["calib_samples"])
    print("exporté :", sorted(x.name for x in out.glob("*.onnx")))


if __name__ == "__main__":
    main()
