"""Convertit les annotations WIDER FACE (wider_face_*_bbx_gt.txt) en JSON utilisé par
mlops/eval_blur.py : {"chemin/img.jpg": [[x1,y1,x2,y2], ...]}."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def convert(txt: Path) -> dict:
    lines = txt.read_text().splitlines()
    out, i = {}, 0
    while i < len(lines):
        name, n = lines[i].strip(), int(lines[i + 1])
        i += 2
        boxes = []
        for _ in range(max(n, 1)):
            v = lines[i].split()
            i += 1
            x, y, w, h = map(int, v[:4])
            if n and w >= 10 and h >= 10:  # ignore les visages minuscules
                boxes.append([x, y, x + w, y + h])
        out[name] = boxes
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("txt")
    ap.add_argument("out")
    a = ap.parse_args()
    Path(a.out).write_text(json.dumps(convert(Path(a.txt))))
