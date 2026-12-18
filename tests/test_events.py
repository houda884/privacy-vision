from collections import Counter

from privacyvision.config import LineCfg, ZoneCfg
from privacyvision.events import EventEngine, point_in_polygon, segments_cross
from privacyvision.simulate import build_scenario
from privacyvision.types import Track


def tr(tid, x, y):
    return Track(tid, (x - 10, y - 40, x + 10, y), 0.9)


def test_geometry():
    sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert point_in_polygon((5, 5), sq) and not point_in_polygon((15, 5), sq)
    assert segments_cross((0, 0), (10, 10), (0, 10), (10, 0))
    assert not segments_cross((0, 0), (1, 1), (5, 5), (6, 5))


def test_line_crossing_both_directions():
    eng = EventEngine("c", [], [LineCfg("l", (0, 0.5), (1, 0.5))])
    ev = []
    for y in (40, 60):  # haut -> bas : in
        ev += eng.update([tr(1, 50, y)], 0, (100, 100))
    for y in (60, 40):  # bas -> haut : out
        ev += eng.update([tr(2, 20, y)], 1, (100, 100))
    ev += eng.update([tr(2, 20, 30)], 2, (100, 100))
    assert [e.type for e in ev] == ["line_in", "line_out"]
    assert eng.counts["l"] == {"in": 1, "out": 1}


def test_invert_line():
    eng = EventEngine("c", [], [LineCfg("l", (0, 0.5), (1, 0.5), invert=True)])
    ev = eng.update([tr(1, 50, 40)], 0, (100, 100)) + eng.update([tr(1, 50, 60)], 1, (100, 100))
    assert ev[0].type == "line_out"


def test_intrusion_once_and_reentry():
    z = ZoneCfg("r", [(0.5, 0.5), (1, 0.5), (1, 1), (0.5, 1)], "restricted")
    eng = EventEngine("c", [z], [])
    seq = [(20, 20), (60, 60), (70, 70), (20, 20), (60, 60)]
    types = [e.type for i, p in enumerate(seq) for e in eng.update([tr(1, *p)], i, (100, 100))]
    assert types == ["intrusion", "intrusion"]  # une par entrée, pas une par image


def test_loitering_threshold_and_single_alert():
    z = ZoneCfg("hall", [(0, 0), (1, 0), (1, 1), (0, 1)], "monitored", max_dwell_s=10)
    eng = EventEngine("c", [z], [])
    out = []
    for t in range(0, 30):
        out += eng.update([tr(1, 50, 50)], float(t), (100, 100))
    assert [e.type for e in out] == ["loitering"]
    assert out[0].duration_s >= 10 and out[0].ts == 10.0
    assert eng.occupancy["hall"] == 1


def test_state_cleanup_for_lost_tracks():
    z = ZoneCfg("r", [(0, 0), (1, 0), (1, 1), (0, 1)], "restricted")
    eng = EventEngine("c", [z], [], lost_timeout_s=2)
    eng.update([tr(1, 50, 50)], 0, (100, 100))
    eng.update([], 10, (100, 100))
    assert not eng._seen and not eng._entered and not eng._prev


def test_scenario_exact_without_noise():
    sc = build_scenario(seed=1, noise_px=0.0)
    eng = EventEngine("s", sc.zones, sc.lines)
    got = Counter(e.type for i, f in enumerate(sc.frames) for e in eng.update(f, i / sc.fps, sc.size))
    assert dict(got) == sc.expected


def test_count_error_under_10_percent_with_noise():
    for seed in range(10):
        sc = build_scenario(seed=seed, noise_px=1.5)
        eng = EventEngine("s", sc.zones, sc.lines)
        got = Counter(e.type for i, f in enumerate(sc.frames) for e in eng.update(f, i / sc.fps, sc.size))
        flow_exp = sc.expected["line_in"] + sc.expected["line_out"]
        flow_got = got["line_in"] + got["line_out"]
        assert abs(flow_got - flow_exp) / flow_exp <= 0.10
        assert got["intrusion"] == sc.expected["intrusion"]
        assert got["loitering"] == sc.expected["loitering"]
