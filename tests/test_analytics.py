import numpy as np
import pandas as pd
import pytest

from space_retail.analytics import TAKE, Analysis
from space_retail.session import (ACTION_COLUMNS, CHECKOUT, SHELF, STAFF, TRACK_COLUMNS,
                                  Session, Zone)
from space_retail.simulate import simulate_store


def box(x1, x2):
    return [[x1, 0], [x2, 0], [x2, 1], [x1, 1]]


def make(paths, actions=(), analysed=True, dt=0.5):
    """paths: {track: [(x, seconds), ...]} on a 100x100 image."""
    rows = []
    for tid, legs in paths.items():
        t = 0.0
        for x, seconds in legs:
            for _ in range(int(seconds / dt)):
                if x is not None:
                    rows.append((int(t / dt), t, tid, x - 2, 30, x + 2, 50, 0.9))
                t += dt
    return Session("t", 100, 100, 30.0, dt,
                   [Zone("a", "A", SHELF, box(0, .3)), Zone("b", "B", SHELF, box(.31, .6)),
                    Zone("c", "C", CHECKOUT, box(.7, 1))],
                   pd.DataFrame(rows, columns=TRACK_COLUMNS),
                   pd.DataFrame(list(actions), columns=ACTION_COLUMNS),
                   np.zeros((100, 100, 3), np.uint8), actions_analysed=True, actions_trusted=analysed)


def test_dwell_time_is_exact():
    a = Analysis(make({1: [(10, 5), (65, 2), (45, 4)]}))
    assert a.visits.dwell.tolist() == [5.0, 4.0]


def test_short_absence_is_bridged_and_long_one_is_not():
    assert Analysis(make({1: [(10, 4), (None, 1), (10, 4)]})).visits.dwell.tolist() == [9.0]
    assert Analysis(make({1: [(10, 4), (None, 3), (10, 4)]})).visits.dwell.tolist() == [4.0, 4.0]


def test_stop_threshold():
    s = make({1: [(10, 5)], 2: [(10, 2)]})
    row = Analysis(s, stop_s=3).zone_stats.iloc[0]
    assert (row.visitors, row.stoppers, row.stop_rate) == (2, 1, 0.5)
    assert Analysis(s, stop_s=6).zone_stats.iloc[0].stoppers == 0


def test_funnel_and_journey():
    s = make({1: [(10, 5), (45, 5), (80, 5)], 2: [(10, 5)], 3: [(80, 5)]},
             [(1, 1, 2, "a", TAKE, .9)])
    a = Analysis(s)
    assert a.funnel() == [("detected", 3), ("visited", 2), ("stopped", 2),
                          ("interacted", 1), ("checkout", 1)]
    assert a.journeys()[1] == ("a", "b")
    assert a.transitions().loc["a", "b"] == 1
    assert a.transitions().to_numpy().sum() == 1


def test_untrusted_actions_do_not_hide_checkout():
    s = make({1: [(10, 5), (80, 5)]}, analysed=False)
    assert Analysis(s).funnel() == [("detected", 1), ("visited", 1), ("stopped", 1),
                                    ("checkout", 1)]


def test_outside_share():
    assert Analysis(make({1: [(10, 5), (65, 5)]})).outside_share() == pytest.approx(.5)


def with_staff_zone(s):
    s.zones.append(Zone("s", "Staff", STAFF, box(.61, .69)))
    return s


def test_staff_are_left_out_of_every_figure():
    paths = {1: [(10, 5), (80, 2)], 2: [(65, 8), (10, 5)]}  # 2: a cashier who also stops at A
    act = [(2, 8.5, 9.5, "a", TAKE, .9)]
    a, customers = Analysis(with_staff_zone(make(paths, act))), Analysis(make({1: paths[1]}))
    assert (a.n_tracks, a.n_staff) == (1, 1)
    assert a.funnel() == customers.funnel() and a.interactions.empty
    assert a.zone_stats.equals(customers.zone_stats)
    assert (a.heatmap() == customers.heatmap()).all()
    assert a.occupancy().equals(customers.occupancy())


def test_a_customer_passing_through_the_staff_zone_still_counts():
    a = Analysis(with_staff_zone(make({1: [(10, 5), (65, 3)]})))
    assert (a.n_tracks, a.n_staff) == (1, 0)


def test_only_staff_in_view():
    a = Analysis(with_staff_zone(make({1: [(65, 8)]})))
    assert (a.n_tracks, a.n_staff) == (0, 1) and a.funnel()[0][1] == 0
    assert a.heatmap().max() == 0 and a.outside_share() == 0


def test_flicker_is_ignored():
    assert Analysis(make({1: [(10, 5)], 2: [(10, .5)]})).n_tracks == 1


def test_occupancy_conserves_person_time():
    a = Analysis(make({1: [(10, 10)], 2: [(10, 5)]}))
    occ = a.occupancy(bins=30)
    assert occ.people.sum() * 1.0 == pytest.approx(15)


def test_empty_session():
    a = Analysis(make({}))
    assert a.n_tracks == 0 and a.funnel()[0][1] == 0
    assert a.heatmap().max() == 0 and len(a.journeys()) == 0


def test_simulation_is_consistent_and_round_trips(tmp_path):
    s = simulate_store()
    a = Analysis(s)
    counts = [n for _, n in a.funnel()]
    assert counts == sorted(counts, reverse=True) and counts[-1] > 0
    # Nobody interacts in a zone where they are not standing.
    m = s.actions.merge(a.visits, on=["track_id", "zone_id"])
    inside = m[(m.t_start_x >= m.t_start_y) & (m.t_end_x <= m.t_end_y + .5)]
    assert len(inside.drop_duplicates(ACTION_COLUMNS[:1] + ["t_start_x"])) == len(s.actions)
    s.save(tmp_path / "s")
    b = Analysis(Session.load(tmp_path / "s"))
    assert b.funnel() == a.funnel()
