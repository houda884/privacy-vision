"""Rappel de floutage : part des visages/plaques de vérité terrain réellement masqués.
Un visage manqué est une fuite de vie privée -> viser >= 98 %.

  python mlops/eval_blur.py --images data/faces/val --labels data/faces/val.json
Format labels : {"img.jpg": [[x1,y1,x2,y2], ...]} (voir scripts/convert_widerface.py).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2

from privacyvision.blur import Anonymizer, FaceDetector, blur_recall
from privacyvision.config import PrivacyCfg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--face-model", default="models/face_detection_yunet_2023mar.onnx")
    ap.add_argument("--head-fallback", action="store_true", help="évalue aussi sans boîtes personne (faux)")
    ap.add_argument("--out", default="reports/blur.json")
    a = ap.parse_args()
    labels = json.loads(Path(a.labels).read_text())
    anon = Anonymizer(PrivacyCfg(), FaceDetector(a.face_model))
    total = hit = 0
    for name, boxes in labels.items():
        img = cv2.imread(str(Path(a.images) / name))
        if img is None or not boxes:
            continue
        safe = anon.anonymize(img)
        for b in boxes:
            total += 1
            hit += blur_recall([b], safe.regions) == 1.0
    res = {"images": len(labels), "faces": total, "blur_recall": hit / max(1, total)}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
