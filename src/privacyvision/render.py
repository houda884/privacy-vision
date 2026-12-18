"""Surcouche visuelle dessinée uniquement sur une image déjà floutée."""

from __future__ import annotations

import cv2
import numpy as np


def draw_overlay(image: np.ndarray, tracks: list, cam, engine, w: int, h: int) -> np.ndarray:
    out = image.copy()
    for z in cam.zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z.polygon], np.int32)
        color = (0, 0, 255) if z.kind == "restricted" else (0, 165, 255)
        cv2.polylines(out, [pts], True, color, 2)
        cv2.putText(out, f"{z.name} ({engine.occupancy.get(z.name, 0)})", tuple(pts[0]),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
    for ln in cam.lines:
        a, b = (int(ln.start[0] * w), int(ln.start[1] * h)), (int(ln.end[0] * w), int(ln.end[1] * h))
        cv2.line(out, a, b, (0, 255, 255), 2)
    for t in tracks:
        x1, y1, x2, y2 = map(int, t.bbox)
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 200, 0), 2)
        cv2.putText(out, f"#{t.track_id}", (x1, max(12, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 200, 0), 1, cv2.LINE_AA)
    y = 20
    for name, c in engine.counts.items():
        cv2.putText(out, f"{name}: in {c['in']} / out {c['out']}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        y += 22
    return out
