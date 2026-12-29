import numpy as np
import pandas as pd

from space_retail.session import TRACK_COLUMNS
from space_retail.stitch import Appearance, stitch

RED, BLUE = (0, 0, 200), (200, 0, 0)


def build(spans):
    """spans: {track: (start s, end s, x, colour)} sampled at 10 fps."""
    look, rows = Appearance(), []
    for tid, (t0, t1, x, colour) in spans.items():
        for f in range(int(t0 * 10), int(t1 * 10)):
            box = (tid, x, 20, x + 40, 120, .9)
            image = np.full((150, 600, 3), 255, np.uint8)
            image[20:120, x:x + 40] = colour
            colours, hidden = Appearance.look(image, np.array([box[1:5]]))
            look.add(tid, colours[0], hidden[0])
            rows.append((f, f / 10, *box))
    return pd.DataFrame(rows, columns=TRACK_COLUMNS), look


def ids(spans):
    return sorted(stitch(*build(spans)).track_id.unique())


def test_same_clothes_nearby_are_joined_in_chain():
    assert ids({1: (0, 3, 50, RED), 2: (5, 7, 60, RED), 3: (8, 9, 70, RED)}) == [1]


def test_other_clothes_are_not_joined():
    assert ids({1: (0, 3, 50, RED), 2: (4, 7, 60, BLUE)}) == [1, 2]


def test_two_people_present_together_are_not_joined():
    assert ids({1: (0, 5, 50, RED), 2: (2, 8, 60, RED)}) == [1, 2]


def test_too_far_or_too_late_are_not_joined():
    assert ids({1: (0, 3, 0, RED), 2: (3.2, 7, 500, RED)}) == [1, 2]
    assert ids({1: (0, 3, 50, RED), 2: (35, 37, 50, RED)}) == [1, 2]


def test_short_overlap_keeps_one_box_per_frame():
    out = stitch(*build({1: (0, 3, 50, RED), 2: (2.8, 6, 55, RED)}))
    assert out.track_id.nunique() == 1 and not out.duplicated(["frame"]).any()


def mixed(shares):
    """Colour vector with the given shares in its first bins."""
    out = np.zeros(192)
    out[:len(shares)] = shares
    return out


def joined(gap, away, other):
    """Are two pieces joined, given absence (s), distance (body heights) and colours?"""
    look, rows = Appearance(), []
    for tid, t0, x, colours in ((1, 0, 0, [1]), (2, 2 + gap, 100 * away, other)):
        look.add(tid, mixed(colours))
        rows += [(int((t0 + s) * 10), t0 + s, tid, x, 20, x + 40, 120, .9) for s in (0, 1, 2)]
    return stitch(pd.DataFrame(rows, columns=TRACK_COLUMNS), look).track_id.nunique() == 1


def test_long_absence_and_distance_need_closer_colours():
    nearly = [.64, .36]  # similarity 0.8
    assert joined(3, 0, nearly)
    assert not joined(28, 0, nearly) and joined(28, 0, [1])
    assert not joined(6, 3, nearly) and joined(6, 3, [1])


def test_joining_two_pieces_can_reveal_a_third():
    # The last piece is unlike the middle one (0.59) but like the first two together (0.79).
    look, rows = Appearance(), []
    for tid, start, end, colours in ((1, 0, 2, [.9, .1]), (2, 4, 30, [.35, .65]), (3, 33, 35, [1])):
        look.add(tid, mixed(colours))
        rows += [(t * 10, t, tid, 0, 20, 40, 120, .9) for t in range(start, end + 1)]
    assert stitch(pd.DataFrame(rows, columns=TRACK_COLUMNS), look).track_id.nunique() == 1
