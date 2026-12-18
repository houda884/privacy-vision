"""Évalue un modèle (mAP, rappel, précision, FPS, taille) sur le jeu de test FIXE et
écrit un JSON consommé par la barrière de qualité. Compare fp32 / int8 / .pt."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2
import yaml


def bench_fps(model, video: str, n: int, imgsz: int) -> tuple:
    cap = cv2.VideoCapture(video)
    frames = []
    while len(frames) < n:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    if len(frames) < 10:
        return None, None
    for f in frames[:5]:  # échauffement
        model.predict(f, imgsz=imgsz, classes=[0], verbose=False)
    times = []
    for f in frames[5:]:
        t = time.perf_counter()
        model.predict(f, imgsz=imgsz, classes=[0], verbose=False)
        times.append(time.perf_counter() - t)
    times.sort()
    return len(times) / sum(times), times[int(0.95 * (len(times) - 1))] * 1000


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--variant", required=True)
    ap.add_argument("--params", default="params.yaml")
    ap.add_argument("--out", default=None)
    ap.add_argument("--mlflow", action="store_true")
    a = ap.parse_args()
    p = yaml.safe_load(Path(a.params).read_text())
    from ultralytics import YOLO

    model = YOLO(a.weights)
    imgsz = p["train"]["imgsz"]
    v = model.val(data=p["train"]["data"], split="test", imgsz=imgsz, classes=[0], verbose=False)
    fps, p95 = bench_fps(model, p["evaluate"]["bench_video"], p["evaluate"]["bench_frames"], imgsz)
    metrics = {
        "variant": a.variant, "weights": a.weights,
        "size_mb": round(Path(a.weights).stat().st_size / 1e6, 2),
        "map50": float(v.box.map50), "map50_95": float(v.box.map),
        "precision": float(v.box.mp), "recall": float(v.box.mr),
        "fps": fps, "latency_ms_p95": p95,
    }
    out = Path(a.out or f"reports/metrics_{a.variant}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))
    if a.mlflow:
        import mlflow

        mlflow.set_experiment("privacyvision-person")
        with mlflow.start_run(run_name=f"eval-{a.variant}"):
            mlflow.log_param("variant", a.variant)
            mlflow.log_metrics({k: x for k, x in metrics.items() if isinstance(x, (int, float))})


if __name__ == "__main__":
    main()
