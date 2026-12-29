import numpy as np
import pandas as pd
import pytest

from space_retail import pipeline
from space_retail.reach import (REACH, REACH_LOW, best_overlap, events, is_reaching,
                                is_reaching_low, recognise)


def body(wrist, confidence=.9):
    """Standing person, torso 50 px, right arm hanging, left wrist at `wrist`."""
    k = np.zeros((17, 3))
    k[:, 2] = .9
    k[5, :2], k[6, :2] = (40, 50), (60, 50)
    k[11, :2], k[12, :2] = (42, 100), (58, 100)
    k[9, :2], k[10, :2] = wrist, (62, 100)
    k[9, 2] = confidence
    return k


@pytest.mark.parametrize("wrist,expected", [
    ((0, 55), True),      # straight out
    ((20, 10), True),     # up to a high shelf
    ((38, 100), False),   # hanging
    ((58, 70), False),    # arms crossed
])
def test_arm_positions(wrist, expected):
    assert (is_reaching(body(wrist), 150) > 0) == expected


def test_uncertain_wrist_is_ignored():
    assert is_reaching(body((0, 55), confidence=.2), 150) == 0


def bent(degrees, wrist_drop=45):
    """The same person leaning forward, arms dropping straight from the shoulders."""
    k = body((38, 100))
    a = np.radians(degrees)
    for shoulder, wrist, x in ((5, 9, 40), (6, 10, 60)):
        k[shoulder, :2] = x - 50 * np.sin(a), 100 - 50 * np.cos(a)
        k[wrist, :2] = k[shoulder, :2] + (0, wrist_drop)
    return k


@pytest.mark.parametrize("pose,expected", [
    (bent(45), True),
    (bent(0), False),                  # standing, arms hanging
    (bent(15), False),                 # leaning slightly, as on a cart
    (bent(45, wrist_drop=10), False),  # bent, hands held high
])
def test_bending_down_to_a_low_shelf(pose, expected):
    assert (is_reaching_low(pose, 150) > 0) == expected
    assert is_reaching(pose, 150) == 0


def facing(torso, wrist_drop):
    """Facing the camera: bending shortens the torso on screen without tilting it."""
    k = bent(0)
    for shoulder, wrist in ((5, 9), (6, 10)):
        k[shoulder, 1] = 100 - torso
        k[wrist, 1] = 100 - torso + wrist_drop
    return k


@pytest.mark.parametrize("pose,expected", [
    (facing(40, 65), True),    # bent forward, hands far below the hips
    (facing(50, 50), False),   # upright, arms hanging or carrying a bag
    (facing(50, 65), False),   # upright, long arms
])
def test_bending_towards_the_camera(pose, expected):
    assert (is_reaching_low(pose, 150) > 0) == expected


def test_bending_needs_visible_hips():
    pose = bent(45)
    pose[11, 2] = .1
    assert is_reaching_low(pose, 150) == 0


def test_event_kind_follows_most_of_its_samples():
    s = samples(np.arange(0, 1, .1))
    s["low"] = [True] * 7 + [False] * 3
    assert events(s, .1).action.tolist() == [REACH_LOW]
    s["low"] = [True] * 3 + [False] * 7
    assert events(s, .1).action.tolist() == [REACH]


def samples(times, zone="a"):
    return pd.DataFrame({"track_id": 1, "t": times, "zone_id": zone, "score": .8, "low": False})


def test_events_merge_short_gaps_and_drop_flicker():
    t = list(np.arange(0, 1, .1)) + list(np.arange(1.5, 2.5, .1)) + [8.0]
    out = events(samples(t), .1)
    assert len(out) == 1 and out.iloc[0].action == REACH
    assert out.iloc[0].t_end == pytest.approx(2.5)


def test_two_stray_frames_are_not_a_gesture():
    assert events(samples([0, .9]), .1).empty


def test_best_overlap():
    boxes = np.array([[0, 0, 10, 10], [100, 0, 110, 10]])
    assert best_overlap(np.array([101, 0, 111, 10]), boxes) == 1
    assert best_overlap(np.array([50, 0, 60, 10]), boxes) is None
    assert best_overlap(np.array([0, 0, 1, 1]), np.zeros((0, 4))) is None


def test_recognise_only_looks_during_stops(tmp_path):
    video = tmp_path / "v.mp4"
    gen, _ = pipeline._writer(video, 320, 240, 10)
    for _ in range(40):
        gen.send(np.zeros((240, 320, 3), np.uint8).tobytes())
    gen.close()
    located = pd.DataFrame([(f, f / 10, 1, 100, 50, 150, 200, "a") for f in range(40)],
                           columns=["frame", "t", "track_id", "x1", "y1", "x2", "y2", "zone_id"])
    stops = pd.DataFrame({"track_id": [1], "zone_id": ["a"], "t_start": [1.], "t_end": [3.],
                          "dwell": [2.]})
    calls = []

    def reader(image, box):
        calls.append(1)
        return body((0, 55))
    out = recognise(video, located, stops, .1, reader)
    assert len(calls) == 20
    assert out.iloc[0].t_start == 1.0 and out.iloc[0].t_end == pytest.approx(3.0)


def test_unknown_method_is_refused(tmp_path):
    with pytest.raises(ValueError):
        pipeline.analyse(tmp_path / "x.mp4", [], "x", method="magic")
