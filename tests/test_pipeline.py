"""Intégration : vidéo -> pistes simulées -> événements -> floutage -> clips -> alertes."""
import json

import cv2
import numpy as np

from privacyvision.alerts import JsonlSink, MultiSink
from privacyvision.blur import Anonymizer
from privacyvision.config import AppCfg, CameraCfg, PrivacyCfg
from privacyvision.pipeline import Pipeline
from privacyvision.simulate import build_scenario


class Collect:
    def __init__(self):
        self.items = []

    def send(self, kind, payload):
        self.items.append((kind, payload))

    def close(self):
        pass


class ScriptedTracker:
    def __init__(self, frames):
        self.frames, self.i = frames, 0

    def __call__(self, frame):
        out = self.frames[self.i]
        self.i += 1
        return out


class FaceEverywhere:
    def detect(self, frame):
        return [(10, 10, 60, 60)]


def test_end_to_end(tmp_path):
    sc = build_scenario(seed=3, n_in=1, n_out=1, n_intruders=1, n_loiterers=1, size=(320, 180), noise_px=0.0)
    video = str(tmp_path / "in.mp4")
    w = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"mp4v"), sc.fps, (320, 180))
    rng = np.random.default_rng(0)
    for _ in sc.frames:
        w.write(rng.integers(0, 255, (180, 320, 3), dtype=np.uint8))
    w.release()

    pcy = PrivacyCfg(clips_dir=str(tmp_path / "clips"), pre_event_s=1, post_event_s=1, retention_days=7)
    cam = CameraCfg("cam1", video, zones=sc.zones, lines=sc.lines)
    app = AppCfg(cameras=[cam], privacy=pcy)
    sink = Collect()
    anon = Anonymizer(pcy, FaceEverywhere())
    out_video = str(tmp_path / "annot.mp4")
    pipe = Pipeline(cam, app, ScriptedTracker(sc.frames), anon, sink, output=out_video)
    summary = pipe.run()

    types = [p["type"] for k, p in sink.items if k == "events"]
    for t in ("line_in", "line_out", "intrusion", "loitering"):
        assert t in types
    assert "clip_saved" in types
    clips = list((tmp_path / "clips").rglob("*.mp4"))
    assert clips and all(c.with_suffix(".json").exists() for c in clips)
    # chaque alerte ne contient que des métadonnées sans identité
    allowed = {"type", "camera_id", "ts", "track_id", "zone", "line", "duration_s", "clip"}
    assert all(set(p) <= allowed for _, p in sink.items)
    # le clip enregistré est bien flouté : la zone (10,10)-(60,60) est lissée
    cap = cv2.VideoCapture(str(clips[0]))
    ok, frame = cap.read()
    assert ok and frame[15:55, 15:55].std() < 60
    assert summary["frames"] == len(sc.frames) and summary["blur_failures"] == 0
    assert summary["alert_latency_ms_p95"] < 2000


def test_jsonl_sink(tmp_path):
    s = MultiSink([JsonlSink(str(tmp_path / "e.jsonl"))])
    s.send("events", {"type": "intrusion", "camera_id": "c"})
    line = json.loads((tmp_path / "e.jsonl").read_text().strip())
    assert line["kind"] == "events" and line["type"] == "intrusion"
