"""Shelf profiles: labels, and the refusal to label on too little data."""
from types import SimpleNamespace

import pandas as pd
import pytest

from space_retail.analytics import Analysis
from space_retail.insights import PROFILES, generate, level, profiles
from space_retail.simulate import simulate_store


def store(rows, tracks=100, trusted=False):
    """rows: name -> (visitors, stoppers, median stop, interacting)."""
    z = pd.DataFrame([{
        "zone_id": n, "name": n, "visitors": v, "visit_share": v / tracks, "stoppers": s,
        "stop_rate": s / v if v else 0.0, "median_stop": m, "interacting": i,
        "interaction_rate": i / s if s else 0.0} for n, (v, s, m, i) in rows.items()])
    return SimpleNamespace(zone_stats=z, n_tracks=tracks,
                           session=SimpleNamespace(actions_trusted=trusted))


def labels(a):
    return {p.name: p.label for p in profiles(a)}


def test_traffic_and_stops_are_judged_against_the_store_medians():
    found = labels(store({
        "a": (90, 80, 10, 0), "b": (90, 20, 10, 0), "c": (50, 28, 10, 0),
        "d": (50, 28, 10, 0), "e": (20, 19, 10, 0), "f": (20, 2, 10, 0)}))
    assert found == {"a": "Rayon moteur", "b": "Beaucoup de passage, peu d'arrêts",
                     "c": "Dans la moyenne", "d": "Dans la moyenne",
                     "e": "Peu visité, mais retient", "f": "Peu visité, peu d'arrêts"}


def test_every_combination_has_a_label():
    levels = ("low", "average", "high")
    assert set(PROFILES) == {(t, s) for t in levels for s in levels}


def test_same_gap_counts_only_with_enough_people():
    assert level(4, 10, 0.6) == "average"
    assert level(40, 100, 0.6) == "low"
    assert level(0, 0, 0.6) == "average"


def test_small_gap_is_average_even_with_many_people():
    assert level(5500, 10000, 0.6) == "average"


@pytest.mark.parametrize("a", [
    store({"a": (9, 5, 5, 0), "b": (3, 1, 5, 0), "c": (5, 2, 5, 0)}, tracks=9),
    store({"a": (90, 50, 5, 0), "b": (30, 10, 5, 0)}),
])
def test_no_profile_without_enough_people_or_shelves(a):
    assert profiles(a) == []


def test_stop_rate_is_not_judged_below_the_minimum_number_of_visitors():
    cold = profiles(store({"a": (60, 30, 5, 0), "b": (60, 30, 5, 0), "c": (4, 4, 5, 0)}))[2]
    assert cold.label == "Peu visité" and "trop peu pour juger" in cold.evidence


def test_hesitation_needs_trusted_actions():
    rows = {"a": (60, 40, 10, 32), "b": (60, 40, 10, 32), "c": (60, 40, 40, 5)}
    assert labels(store(rows, trusted=True))["c"] == "On s'arrête, on hésite"
    assert labels(store(rows, trusted=False))["c"] == "Dans la moyenne"


def test_profiles_never_contradict_recommendations():
    for seed in range(8):
        a = Analysis(simulate_store(seed=seed))
        found = labels(a)
        for i in generate(a):
            name = i.title.split(" : ")[0]
            if "zone froide" in i.title:
                assert found[name].startswith("Peu visité") or "hésite" in found[name]
            elif "peu d'arrêts" in i.title:
                assert "arrêt" in found[name]
            elif "hésitent" in i.title:
                assert "hésite" in found[name]
