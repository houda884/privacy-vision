"""Affiche (et enregistre) la 1re image d'une vidéo avec les lignes et zones de la config,
pour ajuster les coordonnées de configs/cameras.yaml AVANT de lancer l'analyse.

  python scripts/preview_config.py --config configs/cameras.yaml [--source samples/demo.mp4]
Écrit data/preview.png (image brute d'une vidéo de test : ne pas la commiter).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from privacyvision.config import load_config

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--camera")
    ap.add_argument("--source")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    cam = load_config(a.config).camera(a.camera)
    cap = cv2.VideoCapture(a.source or cam.source)
    ok, img = cap.read()
    cap.release()
    if not ok:
        raise SystemExit(f"impossible de lire la source : {a.source or cam.source}")
    h, w = img.shape[:2]
    for z in cam.zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z.polygon], np.int32)
        col = (0, 0, 255) if z.kind == "restricted" else (0, 165, 255)
        cv2.polylines(img, [pts], True, col, 3)
        cv2.putText(img, z.name, tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, 2)
    for ln in cam.lines:
        p1, p2 = (int(ln.start[0] * w), int(ln.start[1] * h)), (int(ln.end[0] * w), int(ln.end[1] * h))
        cv2.arrowedLine(img, p1, p2, (0, 255, 255), 3, tipLength=0.03)
        cv2.putText(img, f"{ln.name} (sens 'in' : voir README)", p1, cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
    Path("data").mkdir(exist_ok=True)
    cv2.imwrite("data/preview.png", img)
    print(f"écrit data/preview.png ({w}x{h})")
    if a.show:
        cv2.imshow("preview", img)
        cv2.waitKey(0)
