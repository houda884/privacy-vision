"""Dérive de la distribution des détections (éclairage, changement de caméra).
Compare un CSV de référence et un CSV courant (FrameStatsLogger) par test de
Kolmogorov-Smirnov ; rapport Evidently HTML en option si installé.

  python mlops/monitor_drift.py --reference data/stats_ref.csv --current data/stats_cam1.csv
Code retour 3 si dérive détectée (utilisable en cron / alerte Prometheus pushgateway).
"""

from __future__ import annotations

import argparse
import json
import sys

import pandas as pd
from scipy.stats import ks_2samp

FEATURES = ["n_det", "mean_conf", "mean_area_ratio", "brightness"]


def drift(ref: pd.DataFrame, cur: pd.DataFrame, alpha: float = 0.01) -> dict:
    out = {}
    for f in FEATURES:
        stat, pval = ks_2samp(ref[f].dropna(), cur[f].dropna())
        out[f] = {"ks": round(float(stat), 4), "p_value": float(pval), "drift": bool(pval < alpha)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--html", help="rapport Evidently (optionnel)")
    a = ap.parse_args()
    ref, cur = pd.read_csv(a.reference), pd.read_csv(a.current)
    res = drift(ref, cur)
    print(json.dumps(res, indent=2))
    if a.html:
        try:
            from evidently.metric_preset import DataDriftPreset
            from evidently.report import Report

            rep = Report(metrics=[DataDriftPreset()])
            rep.run(reference_data=ref[FEATURES], current_data=cur[FEATURES])
            rep.save_html(a.html)
        except Exception as exc:  # API Evidently variable selon la version
            print(f"rapport Evidently ignoré : {exc}")
    return 3 if any(v["drift"] for v in res.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
