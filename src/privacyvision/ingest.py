"""Ingestion vidéo (EF1) : fichier ou RTSP, avec reconnexion automatique.

- Fichier : l'horodatage est le temps vidéo (idx / fps) -> résultats déterministes.
- Flux live : un thread lit en continu et ne garde que la dernière image
  (pas de latence cumulée si le traitement est plus lent que le flux).
"""

from __future__ import annotations

import logging
import os
import queue
import threading
import time
from typing import Iterator
from urllib.parse import urlsplit, urlunsplit

import cv2

log = logging.getLogger(__name__)
LIVE_SCHEMES = ("rtsp://", "rtsps://", "http://", "https://", "rtmp://")


def redact_uri(uri: str) -> str:
    """Masque les identifiants d'une URL avant journalisation."""
    try:
        p = urlsplit(uri)
        if p.password or p.username:
            host = p.hostname or ""
            if p.port:
                host += f":{p.port}"
            return urlunsplit((p.scheme, f"***@{host}", p.path, "", ""))
    except ValueError:
        return "<uri invalide>"
    return uri


def _sane_fps(fps: float, default: float = 15.0) -> float:
    return fps if 1.0 <= fps <= 120.0 else default


class VideoSource:
    def __init__(self, uri: str, loop: bool = False, reconnect: bool = True, max_backoff_s: float = 30.0):
        self.uri = uri
        self.loop = loop
        self.reconnect = reconnect
        self.max_backoff_s = max_backoff_s
        self.is_live = uri.lower().startswith(LIVE_SCHEMES)
        self.fps = 15.0
        self._stop = threading.Event()
        self._done = threading.Event()
        if self.is_live:
            os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")

    @property
    def is_file(self) -> bool:
        return not self.is_live

    def stop(self) -> None:
        self._stop.set()

    def _open(self) -> cv2.VideoCapture:
        src = int(self.uri) if self.uri.isdigit() else self.uri
        cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG) if self.is_live else cv2.VideoCapture(src)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def frames(self) -> Iterator[tuple]:
        return self._frames_live() if self.is_live else self._frames_file()

    def _frames_file(self) -> Iterator[tuple]:
        idx = 0
        while not self._stop.is_set():
            cap = self._open()
            if not cap.isOpened():
                cap.release()
                raise FileNotFoundError(f"impossible d'ouvrir la source : {redact_uri(self.uri)}")
            self.fps = _sane_fps(cap.get(cv2.CAP_PROP_FPS))
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    break
                yield frame, idx / self.fps
                idx += 1
            cap.release()
            if not self.loop:
                return

    def _frames_live(self) -> Iterator[tuple]:
        q: queue.Queue = queue.Queue(maxsize=1)

        def reader() -> None:
            backoff = 1.0
            while not self._stop.is_set():
                cap = self._open()
                if not cap.isOpened():
                    cap.release()
                    log.warning("flux indisponible (%s), nouvel essai dans %.0fs", redact_uri(self.uri), backoff)
                    if self._stop.wait(backoff):
                        break
                    backoff = min(backoff * 2, self.max_backoff_s)
                    continue
                backoff = 1.0
                self.fps = _sane_fps(cap.get(cv2.CAP_PROP_FPS))
                log.info("flux connecté : %s", redact_uri(self.uri))
                while not self._stop.is_set():
                    ok, frame = cap.read()
                    if not ok:
                        break
                    item = (frame, time.time())
                    try:
                        q.put_nowait(item)
                    except queue.Full:
                        try:
                            q.get_nowait()
                        except queue.Empty:
                            pass
                        try:
                            q.put_nowait(item)
                        except queue.Full:
                            pass
                cap.release()
                if not self.reconnect:
                    break
                log.warning("flux perdu, reconnexion...")
                self._stop.wait(1.0)
            self._done.set()

        threading.Thread(target=reader, daemon=True, name="rtsp-reader").start()
        while True:
            try:
                yield q.get(timeout=1.0)
            except queue.Empty:
                if self._done.is_set() or self._stop.is_set():
                    return
