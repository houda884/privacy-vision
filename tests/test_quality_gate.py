import json
from pathlib import Path

import yaml

from mlops.eval_events import evaluate
from mlops.quality_gate import check

GATE = yaml.safe_load(Path("params.yaml").read_text())["gate"]
OK = json.loads(Path("tests/fixtures/metrics_ok.json").read_text())


def test_gate_passes_on_reference_metrics():
    assert check(OK, GATE) == []


def test_gate_blocks_low_recall_low_fps_and_missing_values():
    assert any("recall" in e for e in check({**OK, "recall": 0.85}, GATE))
    assert any("fps" in e for e in check({**OK, "fps": 6}, GATE))
    assert check({**OK, "fps": None}, GATE)


def test_gate_blur_and_events():
    assert any("blur" in e for e in check(OK, GATE, blur={"blur_recall": 0.9}))
    assert any("count_error" in e for e in check(OK, GATE, events={"count_error": 0.2}))
    assert check(OK, GATE, blur={"blur_recall": 0.99}, events={"count_error": 0.05}) == []


def test_event_evaluation_meets_targets():
    res = evaluate(seeds=8, noise_px=1.5)
    assert res["count_error"] <= GATE["max_count_error"]
    assert res["intrusion_recall"] == 1.0 and res["false_alerts"] == 0
