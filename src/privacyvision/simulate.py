"""Scénarios synthétiques (trajectoires) : tests et évaluation des événements.

Ne contient aucune image de personne : seulement des pistes simulées.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from privacyvision.config import LineCfg, ZoneCfg
from privacyvision.types import Track


@dataclass
class Scenario:
    frames: list
    fps: float
    size: tuple
    expected: dict
    zones: list
    lines: list


def reference_geometry() -> tuple[list, list]:
    zones = [
        ZoneCfg("restricted", [(0.6, 0.05), (0.95, 0.05), (0.95, 0.4), (0.6, 0.4)], "restricted"),
        ZoneCfg("lobby", [(0.55, 0.6), (0.95, 0.6), (0.95, 0.98), (0.55, 0.98)], "monitored", 10.0),
    ]
    lines = [LineCfg("gate", (0.0, 0.5), (1.0, 0.5))]
    return zones, lines


def _pos(path: list, t: float):
    if t < path[0][0] or t > path[-1][0]:
        return None
    for (t0, x0, y0), (t1, x1, y1) in zip(path, path[1:], strict=False):
        if t0 <= t <= t1:
            a = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return x0 + a * (x1 - x0), y0 + a * (y1 - y0)
    return None


def build_scenario(
    seed: int = 0, n_in: int = 3, n_out: int = 2, n_intruders: int = 2, n_loiterers: int = 1,
    size: tuple = (1280, 720), fps: float = 15.0, noise_px: float = 1.0, spread_s: float = 30.0,
) -> Scenario:
    rng = random.Random(seed)  # nosec B311
    w, h = size
    ents: list = []
    for _ in range(n_in):
        s, x, d = rng.uniform(0, spread_s), rng.uniform(0.05, 0.5) * w, rng.uniform(4, 6)
        ents.append([(s, x, 0.2 * h), (s + d, x, 0.8 * h)])
    for _ in range(n_out):
        s, x, d = rng.uniform(0, spread_s), rng.uniform(0.05, 0.5) * w, rng.uniform(4, 6)
        ents.append([(s, x, 0.8 * h), (s + d, x, 0.2 * h)])
    for _ in range(n_intruders):
        s, y = rng.uniform(0, spread_s), 0.3 * h
        ents.append([(s, 0.45 * w, y), (s + 3, 0.8 * w, y), (s + 6, 0.8 * w, y), (s + 9, 0.45 * w, y)])
    for _ in range(n_loiterers):
        s = rng.uniform(0, spread_s)
        ents.append([(s, 0.75 * w, 0.8 * h), (s + 16, 0.75 * w, 0.8 * h)])
    total = max(p[-1][0] for p in ents) + 1.0
    bw, bh = 0.05 * w, 0.2 * h
    frames = []
    for f in range(int(total * fps)):
        t = f / fps
        tracks = []
        for tid, path in enumerate(ents, start=1):
            p = _pos(path, t)
            if p is None:
                continue
            x, y = p[0] + rng.gauss(0, noise_px), p[1] + rng.gauss(0, noise_px)
            tracks.append(Track(tid, (x - bw / 2, y - bh, x + bw / 2, y), 0.9))
        frames.append(tracks)
    zones, lines = reference_geometry()
    expected = {"line_in": n_in, "line_out": n_out, "intrusion": n_intruders, "loitering": n_loiterers}
    return Scenario(frames, fps, size, expected, zones, lines)
