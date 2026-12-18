"""Détection (EF2) et suivi (EF3) de personnes.

Aucune réidentification biométrique : les identifiants de piste sont
temporaires. Backends : ``yolo`` (Ultralytics + ByteTrack, accepte .pt / .onnx /
.engine) et ``hog`` (OpenCV, sans dépendance lourde, qualité limitée).
"""

from __future__ import annotations

from typing import Callable, Optional

import cv2
import numpy as np

from privacyvision.types import Track


def iou(a: tuple, b: tuple) -> float:
    ix1, iy1, ix2, iy2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class IoUTracker:
    """Suivi glouton par IoU, minimal (secours / tests)."""

    def __init__(self, iou_thr: float = 0.3, max_age: int = 15, min_hits: int = 2):
        self.iou_thr, self.max_age, self.min_hits = iou_thr, max_age, min_hits
        self._next = 1
        self._tracks: dict[int, dict] = {}

    def update(self, dets: list) -> list[Track]:
        unmatched = list(range(len(dets)))
        for tr in self._tracks.values():
            best, best_iou = None, self.iou_thr
            for i in unmatched:
                v = iou(tr["bbox"], dets[i][0])
                if v > best_iou:
                    best, best_iou = i, v
            if best is not None:
                tr.update(bbox=dets[best][0], conf=dets[best][1], miss=0, hits=tr["hits"] + 1)
                unmatched.remove(best)
            else:
                tr["miss"] += 1
        for i in unmatched:
            self._tracks[self._next] = {"bbox": dets[i][0], "conf": dets[i][1], "miss": 0, "hits": 1}
            self._next += 1
        self._tracks = {k: v for k, v in self._tracks.items() if v["miss"] <= self.max_age}
        return [
            Track(k, tuple(v["bbox"]), v["conf"])
            for k, v in self._tracks.items()
            if v["miss"] == 0 and v["hits"] >= self.min_hits
        ]


class HogPersonTracker:
    def __init__(self, conf: float = 0.5):
        self.conf = conf
        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        self.tracker = IoUTracker()

    def __call__(self, frame: np.ndarray) -> list[Track]:
        h, w = frame.shape[:2]
        scale = 640.0 / w if w > 640 else 1.0
        small = cv2.resize(frame, None, fx=scale, fy=scale) if scale != 1.0 else frame
        rects, weights = self.hog.detectMultiScale(small, winStride=(8, 8), padding=(8, 8), scale=1.05)
        boxes = [[int(x), int(y), int(rw), int(rh)] for x, y, rw, rh in rects]
        scores = [float(s) for s in np.array(weights).reshape(-1)]
        keep = cv2.dnn.NMSBoxes(boxes, scores, self.conf, 0.4) if boxes else []
        dets = []
        for i in np.array(keep).reshape(-1):
            x, y, bw, bh = boxes[int(i)]
            dets.append(((x / scale, y / scale, (x + bw) / scale, (y + bh) / scale), scores[int(i)]))
        return self.tracker.update(dets)


class YoloPersonTracker:
    def __init__(self, weights: str, conf: float = 0.35, imgsz: int = 640,
                 device: Optional[str] = None, tracker: str = "bytetrack.yaml"):
        from ultralytics import YOLO  # import tardif : dépendance lourde

        self.model = YOLO(weights)
        self.conf, self.imgsz, self.device, self.tracker = conf, imgsz, device, tracker

    def __call__(self, frame: np.ndarray) -> list[Track]:
        r = self.model.track(
            frame, persist=True, classes=[0], conf=self.conf, imgsz=self.imgsz,
            tracker=self.tracker, device=self.device, verbose=False,
        )[0]
        if r.boxes is None or r.boxes.id is None:
            return []
        xyxy = r.boxes.xyxy.cpu().numpy()
        ids = r.boxes.id.int().cpu().tolist()
        conf = r.boxes.conf.cpu().numpy()
        return [Track(int(i), tuple(map(float, b)), float(c)) for i, b, c in zip(ids, xyxy, conf, strict=True)]


class SkippingTracker:
    """Détection toutes les N images (EF2) ; entre deux, réutilise les dernières pistes."""

    def __init__(self, inner: Callable, every_n: int = 1):
        self.inner, self.n, self._i, self._last = inner, max(1, every_n), 0, []

    def __call__(self, frame: np.ndarray) -> list[Track]:
        if self._i % self.n == 0:
            self._last = self.inner(frame)
        self._i += 1
        return self._last


def build_tracker(cfg, every_n: int = 1) -> Callable:
    if cfg.backend == "hog":
        inner: Callable = HogPersonTracker()
    else:
        inner = YoloPersonTracker(cfg.weights, cfg.conf, cfg.imgsz, cfg.device, cfg.tracker)
    return SkippingTracker(inner, every_n) if every_n > 1 else inner
