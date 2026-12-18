"""Télécharge le détecteur de visages YuNet (licence MIT, OpenCV Zoo).
Les poids YOLO (yolov8n.pt) sont téléchargés automatiquement par Ultralytics au 1er lancement."""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
DEST = Path("models/face_detection_yunet_2023mar.onnx")

if __name__ == "__main__":
    DEST.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(URL, DEST)  # nosec B310
    print(f"téléchargé : {DEST} (sha256 {hashlib.sha256(DEST.read_bytes()).hexdigest()})")
    print("Notez ce sha256 dans docs/MODEL_CARD.md pour la traçabilité.")
