"""Floutage (EF6) : visages, plaques, et zone de tête de secours.

Principe « privacy by design » : seule la classe ``Anonymizer`` peut fabriquer un
``SafeFrame``. Tous les modules de sortie (affichage, enregistrement, vidéo)
n'acceptent que des ``SafeFrame``. Politique « fail-closed » : si un détecteur
échoue, l'image entière est pixellisée.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Optional

import cv2
import numpy as np

log = logging.getLogger(__name__)
Box = tuple[int, int, int, int]
_ISSUER = object()


class SafeFrame:
    """Image garantie anonymisée. Non constructible en dehors de ce module."""

    __slots__ = ("_image", "regions")

    def __init__(self, image: np.ndarray, regions: Iterable[Box], _issuer: object = None):
        if _issuer is not _ISSUER:
            raise PermissionError("SafeFrame ne peut être créé que par Anonymizer")
        image.setflags(write=False)
        self._image = image
        self.regions = tuple(regions)

    @property
    def image(self) -> np.ndarray:
        return self._image

    def derive(self, new_image: np.ndarray) -> "SafeFrame":
        """Version annotée d'une image déjà floutée (cadres, textes)."""
        return SafeFrame(new_image, self.regions, _ISSUER)


# ---------------------------------------------------------------- géométrie

def clip_box(b: tuple, w: int, h: int) -> Box:
    x1, y1, x2, y2 = b
    return (max(0, int(x1)), max(0, int(y1)), min(w, int(x2)), min(h, int(y2)))


def expand_box(b: tuple, ratio: float, w: int, h: int) -> Box:
    x1, y1, x2, y2 = b
    dx, dy = (x2 - x1) * ratio / 2, (y2 - y1) * ratio / 2
    return clip_box((x1 - dx, y1 - dy, x2 + dx, y2 + dy), w, h)


def head_box(person: tuple, ratio: float) -> tuple:
    x1, y1, x2, y2 = person
    hh, ww = (y2 - y1) * ratio, (x2 - x1) * 0.7
    cx = (x1 + x2) / 2
    return (cx - ww / 2, y1, cx + ww / 2, y1 + hh)


def blur_region(img: np.ndarray, box: Box, method: str = "gaussian", strength: int = 51) -> None:
    x1, y1, x2, y2 = box
    if x2 - x1 < 2 or y2 - y1 < 2:
        return
    roi = img[y1:y2, x1:x2]
    h, w = roi.shape[:2]
    if method == "pixelate":
        block = max(6, strength // 4)
        small = cv2.resize(roi, (max(1, w // block), max(1, h // block)), interpolation=cv2.INTER_AREA)
        img[y1:y2, x1:x2] = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    else:
        k = max(int(strength) | 1, (max(w, h) // 2) | 1)  # noyau proportionnel à la zone
        img[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (k, k), 0)


def blur_recall(gt_boxes: list, regions: Iterable[Box], min_cover: float = 0.8) -> float:
    """Part des cibles (visages/plaques) couvertes à >= min_cover par une zone floutée."""
    regions = list(regions)
    if not gt_boxes:
        return 1.0
    ok = 0
    for g in gt_boxes:
        area = max(1.0, (g[2] - g[0]) * (g[3] - g[1]))
        covered = 0.0
        for r in regions:
            ix = max(0.0, min(g[2], r[2]) - max(g[0], r[0]))
            iy = max(0.0, min(g[3], r[3]) - max(g[1], r[1]))
            covered = max(covered, ix * iy)
        ok += covered / area >= min_cover
    return ok / len(gt_boxes)


# ---------------------------------------------------------------- détecteurs

class FaceDetector:
    """YuNet (OpenCV) si le modèle est présent, sinon cascade de Haar (moins précise)."""

    def __init__(self, model_path: Optional[str], score: float = 0.6):
        self._yunet = None
        self._haar = []
        if model_path and Path(model_path).exists() and hasattr(cv2, "FaceDetectorYN"):
            self._yunet = cv2.FaceDetectorYN.create(str(model_path), "", (320, 320), score, 0.3, 5000)
        else:
            log.warning("modèle YuNet absent : repli sur Haar (lancer scripts/download_models.py)")
            for name in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
                casc = cv2.CascadeClassifier(cv2.data.haarcascades + name)
                if not casc.empty():  # certaines builds OpenCV n'embarquent pas toutes les cascades
                    self._haar.append(casc)
            if not self._haar:
                log.error("aucun détecteur de visages disponible : seule la zone de tête sera floutée")

    @property
    def available(self) -> bool:
        return self._yunet is not None or bool(self._haar)

    def detect(self, frame: np.ndarray) -> list[Box]:
        h, w = frame.shape[:2]
        if self._yunet is not None:
            self._yunet.setInputSize((w, h))
            _, faces = self._yunet.detect(frame)
            if faces is None:
                return []
            return [clip_box((f[0], f[1], f[0] + f[2], f[1] + f[3]), w, h) for f in faces]
        gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        out: list[Box] = []
        for casc in self._haar:
            for x, y, fw, fh in casc.detectMultiScale(gray, 1.1, 4, minSize=(20, 20)):
                out.append(clip_box((x, y, x + fw, y + fh), w, h))
        return out


class YoloBoxDetector:
    """Détecteur de plaques (poids YOLO ajustés, ex. plaques marocaines)."""

    def __init__(self, weights: str, conf: float = 0.4, device: Optional[str] = None):
        from ultralytics import YOLO

        self.model, self.conf, self.device = YOLO(weights), conf, device

    def detect(self, frame: np.ndarray) -> list[Box]:
        r = self.model.predict(frame, conf=self.conf, device=self.device, verbose=False)[0]
        h, w = frame.shape[:2]
        return [clip_box(tuple(b), w, h) for b in r.boxes.xyxy.cpu().numpy()]


class Anonymizer:
    def __init__(self, cfg, face_detector=None, plate_detector=None):
        self.cfg = cfg
        self.face_detector = face_detector
        self.plate_detector = plate_detector
        self.failures = 0
        if face_detector is not None and not getattr(face_detector, "available", True) \
                and not cfg.always_blur_head:
            raise RuntimeError(
                "aucun détecteur de visages et always_blur_head=false : floutage impossible (fail-closed)")

    def anonymize(self, frame: np.ndarray, person_boxes: Iterable[tuple] = ()) -> SafeFrame:
        out = frame.copy()
        h, w = out.shape[:2]
        c = self.cfg
        try:
            boxes: list = []
            if self.face_detector is not None:
                boxes += self.face_detector.detect(frame)
            if self.plate_detector is not None:
                boxes += self.plate_detector.detect(frame)
            if c.always_blur_head:
                boxes += [head_box(p, c.head_ratio) for p in person_boxes]
            regions = [expand_box(b, c.margin, w, h) for b in boxes]
            for r in regions:
                blur_region(out, r, c.blur_method, c.blur_strength)
        except Exception:  # fail-closed : on ne laisse jamais passer une image non traitée
            self.failures += 1
            log.exception("échec du floutage : image entièrement pixellisée")
            regions = [(0, 0, w, h)]
            blur_region(out, regions[0], "pixelate", 200)
        return SafeFrame(out, regions, _ISSUER)
