"""Enregistrement de clips d'événements (EF7) et rétention automatique.

``ClipRecorder`` n'accepte que des ``SafeFrame`` : impossible d'écrire une image
non floutée sur disque. Le tampon pré-événement est gardé en mémoire (JPEG).
"""

from __future__ import annotations

import collections
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from privacyvision.blur import SafeFrame

log = logging.getLogger(__name__)


class ClipRecorder:
    def __init__(self, camera_id: str, clips_dir: str, fps: float, pre_s: float = 3.0,
                 post_s: float = 5.0, max_clip_s: float = 60.0):
        self.camera_id = camera_id
        self.root = Path(clips_dir)
        self.fps = fps
        self.post_s = post_s
        self.max_clip_s = max_clip_s
        self._buf: collections.deque = collections.deque(maxlen=max(1, int(pre_s * fps)))
        self._pending: list = []
        self._writer: Optional[cv2.VideoWriter] = None
        self._until = 0.0
        self._started = 0.0
        self._types: list = []
        self._path: Optional[Path] = None
        self._frames = 0

    def trigger(self, event_type: str, ts: float) -> None:
        self._pending.append(event_type)

    def push(self, safe: SafeFrame, ts: float) -> Optional[Path]:
        if not isinstance(safe, SafeFrame):
            raise TypeError("ClipRecorder n'accepte que des SafeFrame (image floutée)")
        img = safe.image
        if self._pending:
            if self._writer is None:
                self._open(img, ts)
            self._types += self._pending
            self._until = max(self._until, ts + self.post_s)
            self._pending = []
        if self._writer is None:
            ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if ok:
                self._buf.append((ts, jpg))
            return None
        self._writer.write(img)
        self._frames += 1
        if ts >= self._until or ts - self._started >= self.max_clip_s:
            return self._close()
        return None

    def _open(self, img: np.ndarray, ts: float) -> None:
        now = datetime.now(timezone.utc)
        folder = self.root / self.camera_id / now.strftime("%Y%m%d")
        folder.mkdir(parents=True, exist_ok=True)
        self._path = folder / f"{now.strftime('%H%M%S')}_{uuid.uuid4().hex[:6]}.mp4"
        h, w = img.shape[:2]
        self._writer = cv2.VideoWriter(str(self._path), cv2.VideoWriter_fourcc(*"mp4v"), self.fps, (w, h))
        self._started = self._buf[0][0] if self._buf else ts
        self._frames = 0
        for _, jpg in self._buf:
            self._writer.write(cv2.imdecode(jpg, cv2.IMREAD_COLOR))
            self._frames += 1
        self._buf.clear()
        self._types = []

    def _close(self) -> Optional[Path]:
        if self._writer is None or self._path is None:
            return None
        self._writer.release()
        meta = {
            "camera_id": self.camera_id,
            "events": sorted(set(self._types)),
            "frames": self._frames,
            "fps": self.fps,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "blurred": True,
        }
        self._path.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
        path, self._writer, self._path = self._path, None, None
        return path

    def close(self) -> Optional[Path]:
        return self._close()


def purge_expired(clips_dir: str, retention_days: int, now: Optional[float] = None) -> int:
    """Supprime clips et métadonnées plus vieux que la durée de rétention."""
    root = Path(clips_dir)
    if not root.exists():
        return 0
    limit = (now if now is not None else time.time()) - retention_days * 86400
    deleted = 0
    for f in root.rglob("*"):
        if f.is_file() and not f.is_symlink() and f.suffix in {".mp4", ".json"} and f.stat().st_mtime < limit:
            f.unlink()
            deleted += 1
    for d in sorted((p for p in root.rglob("*") if p.is_dir()), reverse=True):
        try:
            d.rmdir()  # ne supprime que les dossiers vides
        except OSError:
            pass
    if deleted:
        log.info("rétention : %d fichiers supprimés (> %d jours)", deleted, retention_days)
    return deleted
