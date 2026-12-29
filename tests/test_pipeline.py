"""Video-side tests that need no model weights."""
import cv2
import numpy as np
import pandas as pd
import pytest

from space_retail import pipeline
from space_retail.actions import clip_windows, group_labels, recognise
from space_retail.analytics import INSPECT, RETURN, TAKE
from space_retail.insights import generate
from space_retail.analytics import Analysis
from space_retail.session import TRACK_COLUMNS
from space_retail.simulate import simulate_store


@pytest.fixture
def video(tmp_path):
    """4 s at 10 fps; the grey level of each frame encodes its number."""
    path = tmp_path / "v.mp4"
    gen, _ = pipeline._writer(path, 320, 240, 10)
    for f in range(40):
        gen.send(np.full((240, 320, 3), 20 + 5 * f, np.uint8).tobytes())
    gen.close()
    return path


def test_probe(video, tmp_path):
    info = pipeline.probe(video)
    assert (info.width, info.height, round(info.fps)) == (320, 240, 10)
    assert info.duration == pytest.approx(4, abs=.2)
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"nope")
    with pytest.raises(ValueError):
        pipeline.probe(bad)


def test_background_removes_moving_person(tmp_path):
    path = tmp_path / "m.mp4"
    gen, _ = pipeline._writer(path, 320, 240, 10)
    for f in range(40):
        img = np.full((240, 320, 3), 200, np.uint8)
        cv2.rectangle(img, (f * 7, 80), (f * 7 + 30, 200), (0, 0, 0), -1)
        gen.send(img.tobytes())
    gen.close()
    assert pipeline.background(path).min() > 150


def test_clip_windows_stay_inside_the_stop():
    stops = pd.DataFrame({"track_id": [1, 2], "zone_id": ["a", "a"],
                          "t_start": [0., 5.], "t_end": [2., 25.], "dwell": [2., 20.]})
    w = clip_windows(stops)
    assert len(w) == 4
    assert w[0][2:] == (0.0, 2.0) and w[1][2] == 5.0 and w[-1][3] == 25.0


def test_recognise_reads_the_right_frames(video):
    tracks = pd.DataFrame([(f, f / 10, 1, 100, 50, 150, 200, .9) for f in range(40)],
                          columns=TRACK_COLUMNS)
    stops = pd.DataFrame({"track_id": [1], "zone_id": ["a"],
                          "t_start": [1.], "t_end": [3.], "dwell": [2.]})
    seen = []

    def fake(clip):
        seen.append([int(c.mean()) for c in clip])
        return TAKE, .8
    out = recognise(video, tracks, stops, 10, 320, 240, fake)
    assert out.iloc[0].action == TAKE and len(seen[0]) == 16
    assert seen[0] == sorted(seen[0])
    assert abs(seen[0][0] - 70) < 6 and abs(seen[0][-1] - 165) < 6


def test_label_groups_ignore_pretending():
    g = group_labels({0: "Picking [something] up", 1: "Pretending to pick [something] up",
                      2: "Putting [something] on a surface", 3: "Holding [something]"})
    assert g == {TAKE: [0], RETURN: [2], INSPECT: [3]}


def test_unknown_labels_are_an_error():
    with pytest.raises(ValueError):
        group_labels({0: "LABEL_0"})


def test_head_is_blurred_and_body_is_not():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 255, (240, 100, 3), np.uint8)
    before = img.copy()
    pipeline.blur_head(img, 10, 0, 90, 200)
    assert img[:80, 10:90].std() < before[:80, 10:90].std() / 2
    assert (img[80:] == before[80:]).all()


def test_a_head_alone_at_the_bottom_of_the_image_is_blurred_whole():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 255, (300, 200, 3), np.uint8)
    before = img.copy()
    pipeline.blur_head(img, 50, 200, 130, 299)
    assert img[200:299, 50:130].std() < before[200:299, 50:130].std() / 2


def test_blur_reaches_lower_when_an_arm_is_raised():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 255, (300, 200, 3), np.uint8)
    before = img.copy()
    pipeline.blur_head(img, 0, 0, 200, 200)
    assert img[:130].std() < before[:130].std() / 2
    assert (img[130:] == before[130:]).all()


def test_blur_covers_where_a_fast_person_was_and_will_be():
    tracks = pd.DataFrame({"frame": [0, 5, 10], "track_id": 1, "x1": [0, 50, 100], "y1": 10,
                           "x2": [40, 90, 140], "y2": 90})
    boxes = pipeline.blur_boxes(tracks, stride=5, around=1)
    assert boxes[5] == [(0, 10, 140, 90)]
    assert boxes[0] == [(0, 10, 90, 90)]
    assert boxes[15] == [(100, 10, 140, 90)]  # still blurred just after the track is lost


def test_insights_find_what_the_simulation_planted():
    titles = " | ".join(i.title for i in generate(Analysis(simulate_store())))
    for expected in ("Hygiène : zone froide", "Épicerie : beaucoup de passage",
                     "Surgelés : les clients hésitent", "Boissons : produits souvent reposés"):
        assert expected in titles, titles
