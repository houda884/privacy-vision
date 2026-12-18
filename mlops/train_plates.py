"""Ajustement fin d'un détecteur de PLAQUES (ex. plaques marocaines) pour le floutage.
Données : petit jeu annoté localement au format YOLO (classe 0 = plate), voir docs/DATA.md.
Sortie : models/plates.pt -> à référencer dans configs/cameras.yaml (privacy.plate_model)."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import mlflow
import yaml
from ultralytics import YOLO


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default="params.yaml")
    ap.add_argument("--out", default="models/plates.pt")
    a = ap.parse_args()
    p = yaml.safe_load(Path(a.params).read_text())["plates"]
    mlflow.set_experiment("privacyvision-plates")
    with mlflow.start_run(run_name="plates-ft"):
        mlflow.log_params(p)
        res = YOLO(p["base_model"]).train(data=p["data"], epochs=p["epochs"], imgsz=p["imgsz"],
                                          batch=p["batch"], seed=p["seed"], project="runs", name="plates",
                                          exist_ok=True)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(Path(res.save_dir) / "weights" / "best.pt", a.out)
        mlflow.log_metrics({"map50": float(res.box.map50), "recall": float(res.box.mr)})
        mlflow.log_artifact(a.out, "weights")


if __name__ == "__main__":
    main()
