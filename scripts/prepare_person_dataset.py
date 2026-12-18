"""Construit le jeu « personnes » au format YOLO à partir d'annotations COCO.

  python scripts/prepare_person_dataset.py --images coco/train2017 \
      --ann coco/annotations/instances_train2017.json --out data/person --max-images 8000

Split déterministe (hash du nom de fichier) : 80 % train / 10 % val / 10 % test.
Le jeu test reste FIXE d'une exécution à l'autre : il sert à la barrière de qualité.
Vérifiez la licence des images avant de les redistribuer (voir docs/DATA.md).
"""

from __future__ import annotations

import argparse
import json
import shutil
import zlib
from collections import defaultdict
from pathlib import Path


def split_of(name: str) -> str:
    h = zlib.crc32(name.encode()) % 100
    return "train" if h < 80 else "val" if h < 90 else "test"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--ann", required=True)
    ap.add_argument("--out", default="data/person")
    ap.add_argument("--max-images", type=int, default=8000)
    a = ap.parse_args()
    coco = json.loads(Path(a.ann).read_text())
    imgs = {i["id"]: i for i in coco["images"]}
    boxes = defaultdict(list)
    for an in coco["annotations"]:
        if an["category_id"] == 1 and not an.get("iscrowd") and an["bbox"][2] > 4 and an["bbox"][3] > 4:
            boxes[an["image_id"]].append(an["bbox"])
    out = Path(a.out)
    n = 0
    for iid, bb in sorted(boxes.items()):
        if n >= a.max_images:
            break
        info = imgs[iid]
        src = Path(a.images) / info["file_name"]
        if not src.exists():
            continue
        sp = split_of(info["file_name"])
        (out / "images" / sp).mkdir(parents=True, exist_ok=True)
        (out / "labels" / sp).mkdir(parents=True, exist_ok=True)
        shutil.copy(src, out / "images" / sp / info["file_name"])
        w, h = info["width"], info["height"]
        lines = [f"0 {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} {bw / w:.6f} {bh / h:.6f}" for x, y, bw, bh in bb]
        (out / "labels" / sp / (Path(info["file_name"]).stem + ".txt")).write_text("\n".join(lines))
        n += 1
    (out / "data.yaml").write_text(
        f"path: {out.resolve()}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n  0: person\n")
    print(f"{n} images -> {out}")


if __name__ == "__main__":
    main()
