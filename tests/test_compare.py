"""Before and after: catches a planted change, and stays quiet when nothing changed."""
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from space_retail.analytics import Analysis
from space_retail.compare import (DOWN, FEW, STOPS, UNCLEAR, UP, VISITS, compare, interval,
                                  moved_zones, unmatched)
from space_retail.session import SHELF, Zone
from space_retail.simulate import simulate_store


def store(people, **shelves):
    """shelves: name -> (visitors, stoppers) or (visitors, stoppers, left edge)."""
    zones = [Zone(f"z{i}", n, SHELF, [[x, 0], [x + .2, 0], [x + .2, .2], [x, .2]])
             for i, (n, (_, _, *left)) in enumerate(shelves.items()) for x in [left[0] if left else 0]]
    stats = pd.DataFrame([{"zone_id": z.id, "visitors": shelves[z.name][0],
                           "stoppers": shelves[z.name][1]} for z in zones])
    return SimpleNamespace(n_tracks=people, shelves=zones, zone_stats=stats)


def verdicts(before, after):
    return {(c.name, c.metric): c.verdict for c in compare(before, after)}


def test_interval_matches_a_hand_calculation():
    # (k + 1) / (n + 2): 0.5 for 9 of 18, 0.75 for 14 of 18; 20 people each.
    low, high = interval((9, 18), (14, 18), 1.96)
    margin = 1.96 * (0.25 / 20 + 0.1875 / 20) ** 0.5
    assert (low, high) == pytest.approx((0.25 - margin, 0.25 + margin))


def test_swapping_before_and_after_mirrors_the_range():
    low, high = interval((9, 18), (30, 40), 2)
    assert interval((30, 40), (9, 18), 2) == pytest.approx((-high, -low))


def test_same_gap_is_clear_only_with_enough_people():
    assert verdicts(store(20, a=(8, 5)), store(20, a=(12, 5)))["a", VISITS] == UNCLEAR
    assert verdicts(store(2000, a=(800, 5)), store(2000, a=(1200, 5)))["a", VISITS] == UP
    assert verdicts(store(2000, a=(1200, 5)), store(2000, a=(800, 5)))["a", VISITS] == DOWN


def test_a_longer_video_with_the_same_habits_is_no_change():
    assert set(verdicts(store(100, a=(50, 25)), store(400, a=(200, 100))).values()) == {UNCLEAR}


def test_too_few_people_are_not_judged():
    found = verdicts(store(100, a=(9, 9)), store(100, a=(60, 1)))
    assert found["a", STOPS] == FEW and found["a", VISITS] == UP
    assert set(verdicts(store(0, a=(0, 0)), store(0, a=(0, 0))).values()) == {FEW}


def test_shelves_are_matched_by_name_whatever_their_order():
    a, b = store(100, Drinks=(50, 20), Books=(30, 10)), store(100, books=(30, 10), Toys=(9, 1))
    assert [c.name for c in compare(a, b)] == ["books", "books"]
    assert compare(a, b)[0].before == (30, 100)
    assert unmatched(a, b) == ["Drinks", "Toys"]


def test_a_zone_drawn_elsewhere_is_reported():
    a = store(100, a=(50, 20, 0), b=(50, 20, .5))
    assert moved_zones(a, store(100, a=(50, 20, .01), b=(50, 20, .7))) == ["b"]


def test_simulated_change_is_found_and_nothing_else():
    rows = compare(Analysis(simulate_store()), Analysis(simulate_store(seed=8, changed=True)))
    assert {(c.name, c.metric): c.verdict for c in rows if c.verdict != UNCLEAR} == {
        ("Toiletries", VISITS): UP, ("Groceries", STOPS): UP}


def test_false_alarms_are_rare_when_nothing_changed():
    stores = [Analysis(simulate_store(seed=s, minutes=20)) for s in range(41)]
    alarms = sum(any(c.verdict in (UP, DOWN) for c in compare(a, b))
                 for a, b in zip(stores, stores[1:]))
    assert alarms <= 5  # about 2 expected out of 40


def test_the_website_shows_the_current_figures():
    from scripts.export_web import COMPARISON, comparison
    assert json.loads(COMPARISON.read_text(encoding="utf-8")) == comparison()
