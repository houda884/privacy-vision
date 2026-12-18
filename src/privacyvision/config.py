"""Chargement et validation de la configuration YAML (EF4).

Les coordonnées des zones et lignes sont normalisées (0..1) : elles ne dépendent
pas de la résolution. Les secrets viennent de l'environnement : ``${VAR}`` ou
``${VAR:-defaut}``.
"""

from __future__ import annotations

import dataclasses
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml


class ConfigError(ValueError):
    """Configuration invalide."""


_ENV = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def expand_env(value: Any) -> Any:
    if isinstance(value, str):

        def rep(m: re.Match) -> str:
            v = os.environ.get(m.group(1))
            if v is not None:
                return v
            return m.group(2) if m.group(2) is not None else m.group(0)

        return _ENV.sub(rep, value)
    if isinstance(value, list):
        return [expand_env(v) for v in value]
    if isinstance(value, dict):
        return {k: expand_env(v) for k, v in value.items()}
    return value


@dataclass
class ZoneCfg:
    name: str
    polygon: list
    kind: str = "restricted"  # restricted (intrusion) | monitored (affluence)
    max_dwell_s: Optional[float] = None  # None = pas de détection de maraudage


@dataclass
class LineCfg:
    name: str
    start: tuple
    end: tuple
    invert: bool = False


@dataclass
class CameraCfg:
    id: str
    source: str
    detect_every_n: int = 1
    clip_on: list = field(default_factory=lambda: ["intrusion", "loitering"])
    channel: str = "production"  # production | canary (déploiement progressif)
    zones: list = field(default_factory=list)
    lines: list = field(default_factory=list)


@dataclass
class DetectorCfg:
    backend: str = "yolo"  # yolo | hog (secours sans dépendance)
    weights: str = "yolov8n.pt"
    conf: float = 0.35
    imgsz: int = 640
    device: Optional[str] = None
    tracker: str = "bytetrack.yaml"


@dataclass
class PrivacyCfg:
    blur_method: str = "gaussian"  # gaussian | pixelate
    blur_strength: int = 51
    margin: float = 0.25
    face_model: str = "models/face_detection_yunet_2023mar.onnx"
    face_score: float = 0.6
    always_blur_head: bool = True
    head_ratio: float = 0.30
    plate_model: Optional[str] = None
    plate_conf: float = 0.4
    retention_days: int = 14
    clips_dir: str = "data/clips"
    pre_event_s: float = 3.0
    post_event_s: float = 5.0
    max_clip_s: float = 60.0


@dataclass
class AlertsCfg:
    log: bool = True
    jsonl: Optional[str] = None
    mqtt: Optional[dict] = None
    webhook: Optional[dict] = None


@dataclass
class MonitoringCfg:
    prometheus_port: Optional[int] = None
    stats_csv: Optional[str] = None
    stats_interval_s: float = 60.0


@dataclass
class AppCfg:
    cameras: list
    detector: DetectorCfg = field(default_factory=DetectorCfg)
    privacy: PrivacyCfg = field(default_factory=PrivacyCfg)
    alerts: AlertsCfg = field(default_factory=AlertsCfg)
    monitoring: MonitoringCfg = field(default_factory=MonitoringCfg)

    def camera(self, camera_id: Optional[str] = None) -> CameraCfg:
        if camera_id is None:
            return self.cameras[0]
        for c in self.cameras:
            if c.id == camera_id:
                return c
        raise ConfigError(f"caméra inconnue : {camera_id}")


def _mk(cls, data: Optional[dict], where: str):
    data = data or {}
    if not isinstance(data, dict):
        raise ConfigError(f"{where} doit être un objet")
    allowed = {f.name for f in dataclasses.fields(cls)}
    unknown = set(data) - allowed
    if unknown:
        raise ConfigError(f"{where} : clés inconnues {sorted(unknown)}")
    try:
        return cls(**data)
    except TypeError as exc:
        raise ConfigError(f"{where} : {exc}") from exc


def _check_point(p, where: str) -> tuple:
    if not (isinstance(p, (list, tuple)) and len(p) == 2):
        raise ConfigError(f"{where} : point invalide {p!r}")
    x, y = float(p[0]), float(p[1])
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ConfigError(f"{where} : coordonnées hors de [0,1] : {p!r}")
    return (x, y)


def _build_camera(raw: dict) -> CameraCfg:
    raw = dict(raw)
    zones_raw = raw.pop("zones", []) or []
    lines_raw = raw.pop("lines", []) or []
    cam = _mk(CameraCfg, raw, "camera")
    where = f"camera {cam.id}"
    if cam.detect_every_n < 1:
        raise ConfigError(f"{where} : detect_every_n >= 1")
    if cam.channel not in {"production", "canary"}:
        raise ConfigError(f"{where} : channel doit être production ou canary")
    names: set = set()
    for z in zones_raw:
        zc = _mk(ZoneCfg, z, f"{where} zone")
        if zc.kind not in {"restricted", "monitored"}:
            raise ConfigError(f"{where} zone {zc.name} : kind invalide")
        if len(zc.polygon) < 3:
            raise ConfigError(f"{where} zone {zc.name} : au moins 3 points")
        zc.polygon = [_check_point(p, f"{where} zone {zc.name}") for p in zc.polygon]
        if zc.name in names:
            raise ConfigError(f"{where} : nom dupliqué {zc.name}")
        names.add(zc.name)
        cam.zones.append(zc)
    for ln in lines_raw:
        lc = _mk(LineCfg, ln, f"{where} line")
        lc.start = _check_point(lc.start, f"{where} line {lc.name}")
        lc.end = _check_point(lc.end, f"{where} line {lc.name}")
        if lc.name in names:
            raise ConfigError(f"{where} : nom dupliqué {lc.name}")
        names.add(lc.name)
        cam.lines.append(lc)
    return cam


def parse_config(raw: dict) -> AppCfg:
    raw = expand_env(raw or {})
    cams = raw.pop("cameras", None)
    if not cams:
        raise ConfigError("au moins une caméra est requise")
    cfg = AppCfg(
        cameras=[_build_camera(c) for c in cams],
        detector=_mk(DetectorCfg, raw.pop("detector", None), "detector"),
        privacy=_mk(PrivacyCfg, raw.pop("privacy", None), "privacy"),
        alerts=_mk(AlertsCfg, raw.pop("alerts", None), "alerts"),
        monitoring=_mk(MonitoringCfg, raw.pop("monitoring", None), "monitoring"),
    )
    if raw:
        raise ConfigError(f"clés de premier niveau inconnues : {sorted(raw)}")
    p = cfg.privacy
    if p.blur_method not in {"gaussian", "pixelate"}:
        raise ConfigError("privacy.blur_method : gaussian ou pixelate")
    if not 1 <= int(p.retention_days) <= 365:
        raise ConfigError("privacy.retention_days doit être entre 1 et 365")
    if cfg.detector.backend not in {"yolo", "hog"}:
        raise ConfigError("detector.backend : yolo ou hog")
    ids = [c.id for c in cfg.cameras]
    if len(ids) != len(set(ids)):
        raise ConfigError("identifiants de caméra dupliqués")
    return cfg


def load_config(path: str | Path) -> AppCfg:
    with open(path, encoding="utf-8") as fh:
        return parse_config(yaml.safe_load(fh))
