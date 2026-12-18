import json, os, time
from pathlib import Path
from ultralytics import YOLO
import cv2

MODELS = {
    "pt": "yolov8n.pt",
    "fp32": "models/export/model_fp32.onnx",
    "int8": "models/export/model_int8.onnx",
}
CALIB = sorted(Path("data/calib").glob("*.jpg"))[:10]
if not CALIB:
    raise SystemExit("Aucune image dans data/calib")

imgs = [cv2.imread(str(p)) for p in CALIB]
out = {}

for name, path in MODELS.items():
    if not os.path.exists(path):
        print(f"[SKIP] {name}: fichier absent ({path})")
        continue
    size_mb = round(os.path.getsize(path) / (1024 * 1024), 2)
    model = YOLO(path)
    # warmup
    for im in imgs[:2]:
        model.predict(im, imgsz=416, verbose=False)
    # benchmark
    t0 = time.perf_counter()
    for im in imgs:
        model.predict(im, imgsz=416, verbose=False)
    dt = time.perf_counter() - t0
    ms = (dt / len(imgs)) * 1000
    fps = len(imgs) / dt
    out[name] = {"path": path, "size_mb": size_mb, "latency_ms": round(ms, 1), "fps": round(fps, 2)}
    print(f"{name:5s} | {size_mb:5.2f} MB | {ms:6.1f} ms/img | {fps:5.2f} FPS")

os.makedirs("reports", exist_ok=True)
Path("reports/benchmark_onnx.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print("OK -> reports/benchmark_onnx.json")
