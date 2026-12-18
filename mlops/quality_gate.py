"""Barrière de qualité (CI) : code retour 1 si un seuil n'est pas respecté.

  python mlops/quality_gate.py --metrics reports/metrics_int8.json \
      [--blur reports/blur.json] [--events reports/events.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def check(metrics: dict, gate: dict, blur: dict | None = None, events: dict | None = None) -> list:
    errors = []

    def need(name: str, value, ok) -> None:
        if value is None or not ok(value):
            errors.append(f"{name} = {value}")

    need(f"recall >= {gate['min_recall']}", metrics.get("recall"), lambda v: v >= gate["min_recall"])
    need(f"map50 >= {gate['min_map50']}", metrics.get("map50"), lambda v: v >= gate["min_map50"])
    need(f"fps >= {gate['min_fps']}", metrics.get("fps"), lambda v: v >= gate["min_fps"])
    if blur is not None:
        need(f"blur_recall >= {gate['min_blur_recall']}", blur.get("blur_recall"),
             lambda v: v >= gate["min_blur_recall"])
    if events is not None:
        need(f"count_error <= {gate['max_count_error']}", events.get("count_error"),
             lambda v: v <= gate["max_count_error"])
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", required=True)
    ap.add_argument("--params", default="params.yaml")
    ap.add_argument("--blur")
    ap.add_argument("--events")
    a = ap.parse_args()
    gate = yaml.safe_load(Path(a.params).read_text())["gate"]
    load = lambda f: json.loads(Path(f).read_text()) if f else None  # noqa: E731
    errors = check(load(a.metrics), gate, load(a.blur), load(a.events))
    if errors:
        print("BARRIÈRE DE QUALITÉ : ÉCHEC\n - " + "\n - ".join(errors))
        return 1
    print("BARRIÈRE DE QUALITÉ : OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
