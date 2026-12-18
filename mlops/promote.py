"""Enregistre un modèle dans le registre MLflow et pose un alias (canary | production).
Refuse la promotion si la barrière de qualité échoue.

  python mlops/promote.py --weights models/export/model_int8.onnx \
      --metrics reports/metrics_int8.json --alias canary
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import mlflow
import yaml
from mlflow.tracking import MlflowClient

from mlops.quality_gate import check


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--metrics", required=True)
    ap.add_argument("--alias", choices=["canary", "production"], default="canary")
    ap.add_argument("--name", default="privacyvision-person")
    ap.add_argument("--params", default="params.yaml")
    a = ap.parse_args()
    gate = yaml.safe_load(Path(a.params).read_text())["gate"]
    errors = check(json.loads(Path(a.metrics).read_text()), gate)
    if errors:
        raise SystemExit("promotion refusée : " + "; ".join(errors))
    sha = hashlib.sha256(Path(a.weights).read_bytes()).hexdigest()
    with mlflow.start_run(run_name=f"promote-{a.alias}") as run:
        mlflow.log_artifact(a.weights, "model_file")
        mlflow.log_artifact(a.metrics, "metrics")
        mv = mlflow.register_model(f"runs:/{run.info.run_id}/model_file", a.name)
    client = MlflowClient()
    client.set_model_version_tag(a.name, mv.version, "sha256", sha)
    client.set_model_version_tag(a.name, mv.version, "filename", Path(a.weights).name)
    client.set_registered_model_alias(a.name, a.alias, mv.version)
    print(f"{a.name} v{mv.version} -> alias '{a.alias}' (sha256 {sha[:12]}...)")


if __name__ == "__main__":
    main()
