"""Shelf outlines to floor zones; no model weights needed."""
import cv2
import numpy as np
import pytest

from space_retail import shelves

W, H = 480, 270


def mask(*points):
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.array(points, np.int32)], 1)
    return m > 0


def contains(polygon, x, y):
    pts = (np.array(polygon) * [W - 1, H - 1]).astype(np.float32)
    return cv2.pointPolygonTest(pts, (x, y), False) >= 0


LEFT = mask((0, 0), (150, 60), (150, 120), (0, 250))
RIGHT = mask((479, 0), (330, 60), (330, 120), (479, 250))


def test_floor_between_two_shelves_goes_to_the_nearest():
    right, left = shelves.floor_in_front([RIGHT, LEFT])
    assert contains(left, 170, 180) and not contains(right, 170, 180)
    assert contains(right, 310, 180) and not contains(left, 310, 180)


def test_zone_is_on_the_floor_not_on_the_upper_shelves():
    left, _ = shelves.floor_in_front([LEFT, RIGHT])
    assert not contains(left, 40, 60)


def test_both_sides_of_a_centre_table_are_covered():
    table = mask((220, 80), (260, 80), (330, 269), (150, 269))
    zone = next(z for z in shelves.floor_in_front([LEFT, table, RIGHT]) if contains(z, 240, 262))
    assert contains(zone, 190, 150) and contains(zone, 290, 150)


def test_shelf_filling_the_image_still_gets_a_zone_at_the_bottom():
    zone, = shelves.floor_in_front([mask((0, 30), (479, 30), (479, 269), (0, 269))])
    assert contains(zone, 240, 266) and not contains(zone, 240, 100)


def test_overlapping_shelves_are_kept_once():
    part = mask((0, 0), (100, 40), (100, 120), (0, 200))
    assert len(shelves.distinct([LEFT, part, RIGHT])) == 2


def test_no_shelf_no_zone():
    assert shelves.floor_in_front([]) == []


def test_unknown_weights_are_refused(tmp_path, monkeypatch):
    fake = tmp_path / "shelf-seg.pt"
    fake.write_bytes(b"something else")
    monkeypatch.setattr(shelves, "WEIGHTS", fake)
    with pytest.raises(ValueError):
        shelves.load_model()


def test_sections_come_left_to_right_without_unusable_shelves(monkeypatch):
    speck = mask((200, 10), (204, 10), (204, 14))
    monkeypatch.setattr(shelves, "sample_frames", lambda v: [])
    monkeypatch.setattr(shelves, "find_shelves", lambda f, m: [RIGHT, speck, LEFT])
    monkeypatch.setattr(shelves, "floor_in_front", lambda f: [[[0, 0]], None, [[1, 1]]])
    assert [m is s for m, s in zip(shelves.find_sections("x.mp4"), [LEFT, RIGHT])] == [True, True]


def test_narrower_zones_cover_less_floor():
    area = lambda depth: cv2.contourArea(np.array(
        shelves.floor_in_front([LEFT, RIGHT], depth)[0], np.float32))
    assert area(0.10) < area(shelves.REACH_OUT)


def test_refusing_a_shelf_gives_its_floor_to_the_neighbour():
    table = mask((220, 100), (260, 100), (270, 180), (210, 180))
    with_table = shelves.floor_in_front([LEFT, table])[0]
    alone, = shelves.floor_in_front([LEFT])
    assert contains(alone, 185, 170) and not contains(with_table, 185, 170)


def test_outline_follows_the_shelf():
    shape = shelves.outline(LEFT)
    assert contains(shape, 60, 100) and not contains(shape, 300, 100)
