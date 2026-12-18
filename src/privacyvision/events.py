"""Moteur d'événements (EF5) : franchissement de ligne, intrusion, maraudage.

Logique pure (sans OpenCV) : testable sur des trajectoires synthétiques.
Convention de sens : une ligne va de ``start`` à ``end``. En coordonnées image
(y vers le bas), une ligne dessinée de gauche à droite compte « in » un passage
du haut vers le bas.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable, Optional

from privacyvision.types import Track


@dataclass(frozen=True)
class Event:
    type: str  # line_in | line_out | intrusion | loitering | clip_saved
    camera_id: str
    ts: float
    track_id: Optional[int] = None  # identifiant temporaire de piste
    zone: Optional[str] = None
    line: Optional[str] = None
    duration_s: Optional[float] = None
    clip: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def point_in_polygon(pt: tuple, poly: list) -> bool:
    x, y = pt
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def orient(a: tuple, b: tuple, c: tuple) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def segments_cross(p1: tuple, p2: tuple, q1: tuple, q2: tuple) -> bool:
    d1, d2 = orient(q1, q2, p1), orient(q1, q2, p2)
    d3, d4 = orient(p1, p2, q1), orient(p1, p2, q2)
    return d1 * d2 < 0 and d3 * d4 < 0


class EventEngine:
    def __init__(self, camera_id: str, zones: Iterable, lines: Iterable, lost_timeout_s: float = 3.0):
        self.camera_id = camera_id
        self.zones = list(zones)
        self.lines = list(lines)
        self.lost_timeout_s = lost_timeout_s
        self._prev: dict[int, tuple] = {}
        self._seen: dict[int, float] = {}
        self._entered: dict[tuple, float] = {}
        self._loitered: set = set()
        self.counts = {ln.name: {"in": 0, "out": 0} for ln in self.lines}
        self.occupancy = {z.name: 0 for z in self.zones}

    def update(self, tracks: Iterable[Track], ts: float, frame_wh: tuple) -> list[Event]:
        w, h = frame_wh
        zpx = {z.name: [(x * w, y * h) for x, y in z.polygon] for z in self.zones}
        lpx = {
            ln.name: ((ln.start[0] * w, ln.start[1] * h), (ln.end[0] * w, ln.end[1] * h))
            for ln in self.lines
        }
        events: list[Event] = []
        present: set = set()
        occ = {z.name: 0 for z in self.zones}
        for t in tracks:
            tid = t.track_id
            foot = t.foot
            present.add(tid)
            self._seen[tid] = ts
            prev = self._prev.get(tid)
            if prev is not None:
                for ln in self.lines:
                    a, b = lpx[ln.name]
                    if segments_cross(prev, foot, a, b):
                        positive = orient(a, b, foot) > 0
                        if ln.invert:
                            positive = not positive
                        d = "in" if positive else "out"
                        self.counts[ln.name][d] += 1
                        events.append(Event(f"line_{d}", self.camera_id, ts, tid, line=ln.name))
            self._prev[tid] = foot
            for z in self.zones:
                key = (tid, z.name)
                if point_in_polygon(foot, zpx[z.name]):
                    occ[z.name] += 1
                    if key not in self._entered:
                        self._entered[key] = ts
                        if z.kind == "restricted":
                            events.append(Event("intrusion", self.camera_id, ts, tid, zone=z.name))
                    elif (
                        z.max_dwell_s
                        and key not in self._loitered
                        and ts - self._entered[key] >= z.max_dwell_s
                    ):
                        self._loitered.add(key)
                        events.append(
                            Event(
                                "loitering", self.camera_id, ts, tid, zone=z.name,
                                duration_s=round(ts - self._entered[key], 2),
                            )
                        )
                else:
                    self._entered.pop(key, None)
                    self._loitered.discard(key)
        self.occupancy = occ
        for tid in [k for k, s in self._seen.items() if k not in present and ts - s > self.lost_timeout_s]:
            self._forget(tid)
        return events

    def _forget(self, tid: int) -> None:
        self._seen.pop(tid, None)
        self._prev.pop(tid, None)
        for key in [k for k in self._entered if k[0] == tid]:
            self._entered.pop(key, None)
        self._loitered = {k for k in self._loitered if k[0] != tid}
