"""Évalue comptage, intrusions et maraudage sur scénarios simulés (aucune vidéo).
Sortie : reports/events.json (erreur de comptage, rappel, fausses alertes)."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from privacyvision.events import EventEngine
from privacyvision.simulate import build_scenario


def evaluate(seeds: int = 20, noise_px: float = 1.5) -> dict:
    exp_c: Counter = Counter()
    got_c: Counter = Counter()
    false_alerts = 0
    for seed in range(seeds):
        sc = build_scenario(seed=seed, noise_px=noise_px)
        eng = EventEngine("sim", sc.zones, sc.lines)
        got: Counter = Counter()
        for i, tracks in enumerate(sc.frames):
            for ev in eng.update(tracks, i / sc.fps, sc.size):
                got[ev.type] += 1
        exp_c.update(sc.expected)
        got_c.update(got)
        false_alerts += max(0, got["intrusion"] - sc.expected["intrusion"])
        false_alerts += max(0, got["loitering"] - sc.expected["loitering"])
    flow_exp = exp_c["line_in"] + exp_c["line_out"]
    flow_got = got_c["line_in"] + got_c["line_out"]
    return {
        "scenarios": seeds,
        "count_error": abs(flow_got - flow_exp) / max(1, flow_exp),
        "intrusion_recall": min(got_c["intrusion"], exp_c["intrusion"]) / max(1, exp_c["intrusion"]),
        "loitering_recall": min(got_c["loitering"], exp_c["loitering"]) / max(1, exp_c["loitering"]),
        "false_alerts": false_alerts,
        "expected": dict(exp_c), "detected": dict(got_c),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--noise", type=float, default=1.5)
    ap.add_argument("--out", default="reports/events.json")
    a = ap.parse_args()
    res = evaluate(a.seeds, a.noise)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
