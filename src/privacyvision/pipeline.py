"""Pipeline complet : ingestion -> détection/suivi -> événements -> floutage ->
(clips | affichage). Les alertes (métadonnées) partent dès que l'événement est
détecté ; la vidéo ne sort qu'après floutage."""

from __future__ import annotations

import logging
import threading
import time
from collections import Counter
from typing import Callable, Optional

import cv2
import numpy as np

from privacyvision.alerts import MultiSink, build_sinks
from privacyvision.blur import Anonymizer, FaceDetector, YoloBoxDetector
from privacyvision.config import AppCfg, CameraCfg
from privacyvision.detect import build_tracker
from privacyvision.events import Event, EventEngine
from privacyvision.ingest import VideoSource
from privacyvision.monitoring import FrameStatsLogger, Metrics
from privacyvision.render import draw_overlay
from privacyvision.storage import ClipRecorder, purge_expired

log = logging.getLogger(__name__)


class Pipeline:
    def __init__(self, cam: CameraCfg, app: AppCfg, tracker: Callable, anonymizer: Anonymizer,
                 sink: MultiSink, *, source: Optional[VideoSource] = None, display: bool = False,
                 output: Optional[str] = None, loop: bool = False,
                 metrics: Optional[Metrics] = None, stats_logger: Optional[FrameStatsLogger] = None):
        self.cam, self.app = cam, app
        self.tracker, self.anonymizer, self.sink = tracker, anonymizer, sink
        self.source = source or VideoSource(cam.source, loop=loop)
        self.display, self.output = display, output
        self.metrics = metrics or Metrics(cam.id)
        self.stats_logger = stats_logger
        self.engine = EventEngine(cam.id, cam.zones, cam.lines)

    def stop(self) -> None:
        self.source.stop()

    def run(self, max_frames: Optional[int] = None) -> dict:
        cam, pcy = self.cam, self.app.privacy
        purge_expired(pcy.clips_dir, int(pcy.retention_days))
        recorder: Optional[ClipRecorder] = None
        writer: Optional[cv2.VideoWriter] = None
        latencies: list = []
        counts: Counter = Counter()
        n = 0
        ema_fps = 0.0
        t_start = last_t = last_sys = last_purge = time.perf_counter()
        try:
            for frame, ts in self.source.frames():
                t0 = time.perf_counter()
                delay_ms = (time.time() - ts) * 1000 if self.source.is_live else 0.0
                h, w = frame.shape[:2]
                if recorder is None:
                    recorder = ClipRecorder(cam.id, pcy.clips_dir, self.source.fps,
                                            pcy.pre_event_s, pcy.post_event_s, pcy.max_clip_s)
                tracks = self.tracker(frame)
                t_inf = time.perf_counter()
                for ev in self.engine.update(tracks, ts, (w, h)):
                    self.sink.send("events", ev.to_dict())
                    lat = delay_ms + (time.perf_counter() - t0) * 1000
                    latencies.append(lat)
                    counts[ev.type] += 1
                    self.metrics.event(ev.type, lat)
                    if ev.type in cam.clip_on:
                        recorder.trigger(ev.type, ts)
                safe = self.anonymizer.anonymize(frame, [t.bbox for t in tracks])
                vis = safe.derive(draw_overlay(safe.image, tracks, cam, self.engine, w, h))
                closed = recorder.push(vis, ts)
                if closed is not None:
                    self.sink.send("events", Event("clip_saved", cam.id, ts, clip=closed.name).to_dict())
                if self.output:
                    if writer is None:
                        writer = cv2.VideoWriter(self.output, cv2.VideoWriter_fourcc(*"mp4v"),
                                                 self.source.fps, (w, h))
                    writer.write(vis.image)
                if self.display:
                    cv2.imshow(f"privacyvision - {cam.id} (flou actif, q pour quitter)", vis.image)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
                now = time.perf_counter()
                inst = 1.0 / max(1e-6, now - last_t)
                ema_fps = inst if ema_fps == 0 else 0.9 * ema_fps + 0.1 * inst
                last_t = now
                self.metrics.frame(ema_fps, (t_inf - t0) * 1000)
                if self.stats_logger:
                    self.stats_logger.add(ts, frame, tracks, ema_fps)
                if now - last_sys > 5:
                    self.metrics.system()
                    last_sys = now
                if now - last_purge > 3600:
                    purge_expired(pcy.clips_dir, int(pcy.retention_days))
                    last_purge = now
                n += 1
                if max_frames and n >= max_frames:
                    break
        finally:
            if recorder is not None:
                closed = recorder.close()
                if closed is not None:
                    self.sink.send("events", Event("clip_saved", cam.id, 0.0, clip=closed.name).to_dict())
            if writer is not None:
                writer.release()
            if self.display:
                cv2.destroyAllWindows()
            self.sink.close()
        elapsed = max(1e-6, time.perf_counter() - t_start)
        lat = np.array(latencies) if latencies else np.array([0.0])
        return {
            "camera": cam.id, "frames": n, "fps": round(n / elapsed, 2),
            "events": dict(counts), "counts": self.engine.counts,
            "alert_latency_ms_p50": round(float(np.percentile(lat, 50)), 1),
            "alert_latency_ms_p95": round(float(np.percentile(lat, 95)), 1),
            "blur_failures": self.anonymizer.failures,
        }


def build_pipeline(app: AppCfg, cam: CameraCfg, *, source_override: Optional[str] = None,
                   display: bool = False, output: Optional[str] = None, loop: bool = False) -> Pipeline:
    if source_override:
        cam.source = source_override
    p = app.privacy
    plate = YoloBoxDetector(p.plate_model, p.plate_conf, app.detector.device) if p.plate_model else None
    if plate is None:
        log.warning("aucun détecteur de plaques configuré (privacy.plate_model) : plaques non floutées")
    anonymizer = Anonymizer(p, FaceDetector(p.face_model, p.face_score), plate)
    tracker = build_tracker(app.detector, cam.detect_every_n)
    mon = app.monitoring
    port = int(mon.prometheus_port) if mon.prometheus_port else None
    stats = FrameStatsLogger(mon.stats_csv, float(mon.stats_interval_s)) if mon.stats_csv else None
    return Pipeline(cam, app, tracker, anonymizer, build_sinks(app.alerts), display=display,
                    output=output, loop=loop, metrics=Metrics(cam.id, port), stats_logger=stats)


def run_in_thread(pipeline: Pipeline) -> threading.Thread:
    t = threading.Thread(target=pipeline.run, daemon=True)
    t.start()
    return t
