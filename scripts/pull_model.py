"""Déploiement edge par version : télécharge le modèle d'un alias MLflow (canary |
production), vérifie son sha256 (et sa signature Cosign si fournie) puis l'active.

  python scripts/pull_model.py --alias production --cosign-pub cosign.pub
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess  # nosec B404
from pathlib import Path

import mlflow
from mlflow.tracking import MlflowClient


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="privacyvision-person")
    ap.add_argument("--alias", choices=["canary", "production"], default="production")
    ap.add_argument("--dest", default="models/active")
    ap.add_argument("--cosign-pub")
    a = ap.parse_args()
    mv = MlflowClient().get_model_version_by_alias(a.name, a.alias)
    local = Path(mlflow.artifacts.download_artifacts(artifact_uri=mv.source, dst_path="models/.cache"))
    f = local if local.is_file() else next(p for p in local.rglob("*") if p.is_file())
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    if sha != mv.tags.get("sha256"):
        raise SystemExit("INTÉGRITÉ : sha256 différent du registre, modèle rejeté")
    sig = Path(str(f) + ".sig")
    if a.cosign_pub:
        if not sig.exists():
            raise SystemExit("signature Cosign absente")
        subprocess.run(["cosign", "verify-blob", "--key", a.cosign_pub, "--signature", str(sig), str(f)],  # nosec
                       check=True)
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / ("model" + f.suffix)
    shutil.copy(f, target)
    (dest / "manifest.json").write_text(json.dumps(
        {"name": a.name, "version": mv.version, "alias": a.alias, "sha256": sha}, indent=2))
    print(f"actif : {a.name} v{mv.version} ({a.alias}) -> {target}")


if __name__ == "__main__":
    main()
