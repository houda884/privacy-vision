import cv2
import numpy as np
import pytest

from privacyvision.detect import IoUTracker, SkippingTracker
from privacyvision.ingest import VideoSource, redact_uri


def test_iou_tracker_keeps_ids_and_creates_new():
    t = IoUTracker(min_hits=1)
    a = t.update([((10, 10, 50, 100), 0.9)])
    b = t.update([((14, 12, 54, 102), 0.9), ((200, 10, 240, 100), 0.8)])
    assert a[0].track_id == b[0].track_id and len(b) == 2
    assert len({x.track_id for x in b}) == 2


def test_skipping_tracker_calls_inner_every_n():
    calls = []
    st = SkippingTracker(lambda f: calls.append(1) or [], every_n=3)
    for _ in range(7):
        st(None)
    assert len(calls) == 3


def test_redact_uri():
    assert "secret" not in redact_uri("rtsp://admin:secret@10.0.0.5:554/s1")
    assert redact_uri("video.mp4") == "video.mp4"


def test_file_source_deterministic_timestamps(tmp_path):
    p = str(tmp_path / "v.mp4")
    w = cv2.VideoWriter(p, cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 48))
    for _ in range(20):
        w.write(np.zeros((48, 64, 3), np.uint8))
    w.release()
    src = VideoSource(p)
    ts = [t for _, t in src.frames()]
    assert len(ts) == 20 and abs(ts[10] - 1.0) < 1e-6 and src.is_file


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        list(VideoSource("/nonexistent/x.mp4").frames())
