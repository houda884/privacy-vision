"""Ajustement fin de YOLO (personnes) avec suivi MLflow. Relançable depuis un commit
(seed fixé, paramètres dans params.yaml, données versionnées par DVC)."""

from __future__ import annotations

import argparse
import shutil
import subprocess  # nosec B404
from pathlib import Path

import mlflow
import yaml
from ultralytics import YOLO


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()  # nosec
    except Exception:
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default="params.yaml")
    ap.add_argument("--out", default="models/person_ft.pt")
    ap.add_argument("--experiment", default="privacyvision-person")
    a = ap.parse_args()
    p = yaml.safe_load(Path(a.params).read_text())["train"]

    mlflow.set_experiment(a.experiment)
    with mlflow.start_run(run_name=f"ft-{Path(p['base_model']).stem}"):
        mlflow.log_params({**p, "git_commit": git_commit()})
        model = YOLO(p["base_model"])
        res = model.train(data=p["data"], epochs=p["epochs"], imgsz=p["imgsz"], batch=p["batch"],
                          seed=p["seed"], device=p["device"] or None, classes=[0], project="runs",
                          name="person", exist_ok=True)
        best = Path(res.save_dir) / "weights" / "best.pt"
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(best, a.out)
        mlflow.log_metrics({"map50": float(res.box.map50), "map50_95": float(res.box.map),
                            "precision": float(res.box.mp), "recall": float(res.box.mr),
                            "model_size_mb": Path(a.out).stat().st_size / 1e6})
        mlflow.log_artifact(a.out, "weights")


if __name__ == "__main__":
    main()
