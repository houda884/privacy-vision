"""Supervision : métriques Prometheus (FPS, latence, CPU, température) et journal
de statistiques pour la détection de dérive (éclairage, changement de caméra)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

_PROM: dict = {}


def _prom_init() -> bool:
    if _PROM:
        return True
    try:
        from prometheus_client import Counter, Gauge
    except ImportError:
        return False
    _PROM["fps"] = Gauge("pv_fps", "Images/s traitées", ["camera"])
    _PROM["infer"] = Gauge("pv_inference_ms", "Latence détection+suivi (ms)", ["camera"])
    _PROM["alert"] = Gauge("pv_alert_latency_ms", "Latence de la dernière alerte (ms)", ["camera"])
    _PROM["cpu"] = Gauge("pv_cpu_percent", "Charge CPU", ["camera"])
    _PROM["temp"] = Gauge("pv_temperature_c", "Température (°C)", ["camera"])
    _PROM["events"] = Counter("pv_events_total", "Événements", ["camera", "type"])
    return True


def cpu_temperature_c() -> Optional[float]:
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000.0
    except (OSError, ValueError):
        pass
    try:
        import psutil

        temps = psutil.sensors_temperatures()
        for entries in temps.values():
            if entries:
                return float(entries[0].current)
    except Exception:  # nosec B110
        pass
    return None


class Metrics:
    def __init__(self, camera_id: str, port: Optional[int] = None):
        self.cam = camera_id
        self.enabled = False
        if port and _prom_init():
            from prometheus_client import start_http_server

            start_http_server(int(port))
            self.enabled = True

    def frame(self, fps: float, infer_ms: float) -> None:
        if self.enabled:
            _PROM["fps"].labels(self.cam).set(fps)
            _PROM["infer"].labels(self.cam).set(infer_ms)

    def event(self, etype: str, latency_ms: float) -> None:
        if self.enabled:
            _PROM["events"].labels(self.cam, etype).inc()
            _PROM["alert"].labels(self.cam).set(latency_ms)

    def system(self) -> None:
        if not self.enabled:
            return
        try:
            import psutil

            _PROM["cpu"].labels(self.cam).set(psutil.cpu_percent())
        except ImportError:
            pass
        t = cpu_temperature_c()
        if t is not None:
            _PROM["temp"].labels(self.cam).set(t)


class FrameStatsLogger:
    """Écrit des agrégats (aucune image) pour comparer une période de référence
    et une période courante : nombre de détections, confiance, taille, luminosité."""

    FIELDS = ["ts", "n_det", "mean_conf", "mean_area_ratio", "brightness", "fps"]

    def __init__(self, path: str, interval_s: float = 60.0):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.interval = interval_s
        self._rows: list = []
        self._last: Optional[float] = None
        if not self.path.exists():
            with open(self.path, "w", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerow(self.FIELDS)

    def add(self, ts: float, frame: np.ndarray, tracks: list, fps: float) -> None:
        h, w = frame.shape[:2]
        gray = cv2.cvtColor(cv2.resize(frame, (32, 18)), cv2.COLOR_BGR2GRAY)
        areas = [(t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1]) / (w * h) for t in tracks]
        self._rows.append((
            len(tracks), float(np.mean([t.conf for t in tracks])) if tracks else 0.0,
            float(np.mean(areas)) if areas else 0.0, float(gray.mean()), fps,
        ))
        if self._last is None:
            self._last = ts
        if ts - self._last >= self.interval:
            self.flush(ts)

    def flush(self, ts: float) -> None:
        if not self._rows:
            return
        m = np.mean(np.array(self._rows), axis=0)
        with open(self.path, "a", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow([round(ts, 2)] + [round(float(v), 4) for v in m])
        self._rows, self._last = [], ts
