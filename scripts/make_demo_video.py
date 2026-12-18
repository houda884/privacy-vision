"""Génère une vidéo SYNTHÉTIQUE (bonshommes) à partir d'un scénario simulé, sans aucune
personne réelle. Utile pour tester le floutage/les événements avec --detector hog ou
pour l'intégration. Pour une vraie démonstration, utilisez une vidéo publique (docs/DATA.md)."""

from __future__ import annotations

import argparse

import cv2
import numpy as np

from privacyvision.simulate import build_scenario

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="samples/synthetic.mp4")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    sc = build_scenario(seed=a.seed, size=(960, 540))
    w, h = sc.size
    vw = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), sc.fps, (w, h))
    for tracks in sc.frames:
        img = np.full((h, w, 3), 70, np.uint8)
        for t in tracks:
            x1, y1, x2, y2 = map(int, t.bbox)
            cx = (x1 + x2) // 2
            cv2.circle(img, (cx, y1 + (y2 - y1) // 8), (y2 - y1) // 9, (190, 200, 230), -1)
            cv2.rectangle(img, (x1 + 4, y1 + (y2 - y1) // 4), (x2 - 4, y2), (60, 90, 200), -1)
        vw.write(img)
    vw.release()
    print("écrit", a.out, "| attendu :", sc.expected)
