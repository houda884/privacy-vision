"""Assemble une séquence d'images (ex. MOT17-04-DPM/img1) en vidéo MP4, sans ffmpeg.

  python scripts/frames_to_video.py MOT17-04-DPM/img1 samples/demo.mp4 --fps 30 --seconds 90
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("frames_dir")
    ap.add_argument("out")
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--seconds", type=float, default=90.0)
    a = ap.parse_args()
    files = sorted(Path(a.frames_dir).glob("*.jpg"))[: int(a.fps * a.seconds)]
    if not files:
        raise SystemExit(f"aucune image .jpg dans {a.frames_dir}")
    h, w = cv2.imread(str(files[0])).shape[:2]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    vw = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (w, h))
    for f in files:
        vw.write(cv2.imread(str(f)))
    vw.release()
    print(f"{len(files)} images -> {a.out} ({w}x{h}, {a.fps} FPS)")
