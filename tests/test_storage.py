import os
import time

import numpy as np
import pytest

from privacyvision.blur import Anonymizer
from privacyvision.config import PrivacyCfg
from privacyvision.storage import ClipRecorder, purge_expired


def safe_frame(i=0):
    img = np.full((120, 160, 3), (i * 3) % 255, np.uint8)
    return Anonymizer(PrivacyCfg(), None).anonymize(img)


def test_recorder_rejects_raw_frames(tmp_path):
    rec = ClipRecorder("cam", str(tmp_path), 10)
    with pytest.raises(TypeError):
        rec.push(np.zeros((10, 10, 3), np.uint8), 0.0)


def test_clip_written_with_pre_and_post_buffer(tmp_path):
    rec = ClipRecorder("cam", str(tmp_path), fps=10, pre_s=1, post_s=1)
    closed = None
    for i in range(60):
        ts = i / 10
        if i == 30:
            rec.trigger("intrusion", ts)
        closed = rec.push(safe_frame(i), ts) or closed
    assert closed is not None and closed.exists() and closed.suffix == ".mp4"
    meta = closed.with_suffix(".json").read_text()
    assert '"intrusion"' in meta and '"blurred": true' in meta
    assert closed.parent.parent.name == "cam"


def test_retention_purges_only_expired(tmp_path):
    old = tmp_path / "cam" / "20200101" / "a.mp4"
    new = tmp_path / "cam" / "20990101" / "b.mp4"
    for f in (old, new):
        f.parent.mkdir(parents=True)
        f.write_bytes(b"x")
        f.with_suffix(".json").write_text("{}")
    past = time.time() - 40 * 86400
    for f in (old, old.with_suffix(".json")):
        os.utime(f, (past, past))
    assert purge_expired(str(tmp_path), retention_days=30) == 2
    assert not old.exists() and new.exists()
    assert not old.parent.exists()  # dossier vide supprimé
    assert purge_expired(str(tmp_path / "absent"), 30) == 0
