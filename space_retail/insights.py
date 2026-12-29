"""Shelf profiles and recommendations from explicit rules, each with its figures."""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

from .analytics import Analysis
from .lang import decimal, pct, secs, tr

MIN_SAMPLE = 10  # below this many people, a rate means nothing
MIN_SHELVES = 3  # with two shelves, one is always above the median and the other below
GAP = 0.2        # a share this far from the median, relative to it, is worth naming
Z = 1.64         # and it must also exceed the 90 % margin of error for that many people


@dataclass
class Insight:
    kind: str  # "alert", "opportunity" or "strength"
    title: str
    evidence: str
    advice: str


def level(count: int, total: int, reference: float) -> str:
    """"low", "high" or "average": the share count / total against a reference share."""
    if not total:
        return "average"
    share = count / total
    spread = max(share * (1 - share), reference * (1 - reference))
    gap = max(GAP * reference, Z * sqrt(spread / total))
    return "low" if share <= reference - gap else "high" if share >= reference + gap else "average"


@dataclass
class Profile:
    name: str  # shelf
    label: str
    evidence: str


PROFILES = {  # (traffic, stop rate); stop rate is None below MIN_SAMPLE visitors
    ("high", "high"): ("Star shelf", "Rayon moteur"),
    ("high", "average"): ("Busy", "Très fréquenté"),
    ("high", "low"): ("Many pass, few stop", "Beaucoup de passage, peu d'arrêts"),
    ("average", "high"): ("Holds attention", "Retient les clients"),
    ("average", "average"): ("Average", "Dans la moyenne"),
    ("average", "low"): ("People pass without stopping", "On passe sans s'arrêter"),
    ("low", "high"): ("Few visitors, but they stop", "Peu visité, mais retient"),
    ("low", "average"): ("Few visitors", "Peu visité"),
    ("low", "low"): ("Few visitors, few stops", "Peu visité, peu d'arrêts"),
}


def _references(a: Analysis) -> tuple[float, float]:
    """Median visit share, and median stop rate of the shelves with enough visitors."""
    z = a.zone_stats
    return z.visit_share.median(), z[z.visitors >= MIN_SAMPLE].stop_rate.median()


def _hesitant(a: Analysis) -> tuple[list, float]:
    """Shelves with long stops but few interactions, and the median interaction rate."""
    z = a.zone_stats
    enough = z[z.stoppers >= MIN_SAMPLE]
    if not a.session.actions_trusted or len(enough) < 2:
        return [], 0.0
    median = enough.interaction_rate.median()
    return [r for r in enough.itertuples()
            if r.median_stop >= enough.median_stop.median() and r.interaction_rate < 0.7 * median
            and level(r.interacting, r.stoppers, median) == "low"], median


def profiles(a: Analysis) -> list[Profile]:
    """One label per shelf, against the store's own medians. Empty without enough data."""
    z = a.zone_stats
    if a.n_tracks < MIN_SAMPLE or len(z) < MIN_SHELVES:
        return []
    share, stop_rate = _references(a)
    hesitant = {r.zone_id for r in _hesitant(a)[0]}
    out = []
    for r in z.itertuples():
        traffic = level(r.visitors, a.n_tracks, share)
        evidence = tr(f"{pct(r.visit_share)} of people go there",
                      f"{pct(r.visit_share)} des clients y passent")
        if r.visitors < MIN_SAMPLE:
            label = (tr("Few visitors", "Peu visité") if traffic == "low"
                     else tr("Too few visitors", "Trop peu de visiteurs"))
            evidence += tr(f" ({r.visitors}): too few to judge the stops.",
                           f" ({r.visitors}) : trop peu pour juger les arrêts.")
        elif r.zone_id in hesitant:
            label = tr("They stop, then hesitate", "On s'arrête, on hésite")
            evidence += tr(f". Median stop of {secs(r.median_stop)}, but {pct(r.interaction_rate)} of "
                           "those who stop interact with a product.",
                           f". Arrêt médian de {secs(r.median_stop)}, mais {pct(r.interaction_rate)} "
                           "des clients arrêtés interagissent avec un produit.")
        else:
            label = tr(*PROFILES[traffic, level(r.stoppers, r.visitors, stop_rate)])
            evidence += tr(f", and {pct(r.stop_rate)} of them stop.",
                           f", {pct(r.stop_rate)} d'entre eux s'arrêtent.")
        out.append(Profile(r.name, label, evidence))
    return out


def generate(a: Analysis) -> list[Insight]:
    z = a.zone_stats
    if a.n_tracks < MIN_SAMPLE or len(z) < 2:
        return []
    out: list[Insight] = []
    busy = z[z.visitors >= MIN_SAMPLE]
    median_visitors = z.visitors.median()
    median_share, median_stop_rate = _references(a)

    cold = z.sort_values("visitors").iloc[0]
    if (cold.visitors < 0.6 * median_visitors
            and level(cold.visitors, a.n_tracks, median_share) == "low"):
        out.append(Insight(
            "alert", tr(f"{cold['name']}: cold spot", f"{cold['name']} : zone froide"),
            tr(f"{pct(cold.visit_share)} of paths go there ({cold.visitors:.0f}), "
               f"against {median_visitors:.0f} for the median shelf.",
               f"{pct(cold.visit_share)} des trajectoires y passent ({cold.visitors:.0f}), "
               f"contre {median_visitors:.0f} pour le rayon médian."),
            tr("Put clearer signs towards this shelf, or place a product there that people come for.",
               "Améliorer la signalétique vers ce rayon, ou y placer un produit d'appel.")))

    for r in busy.itertuples():
        if (r.visitors >= median_visitors and r.stop_rate < 0.7 * median_stop_rate
                and level(r.stoppers, r.visitors, median_stop_rate) == "low"):
            out.append(Insight(
                "opportunity",
                tr(f"{r.name}: many pass, few stop", f"{r.name} : beaucoup de passage, peu d'arrêts"),
                tr(f"{r.visitors} visitors, but {pct(r.stop_rate)} stop "
                   f"(shelf median: {pct(median_stop_rate)}).",
                   f"{r.visitors} visiteurs, mais {pct(r.stop_rate)} s'arrêtent "
                   f"(médiane des rayons : {pct(median_stop_rate)})."),
                tr("Try a display at the end of the aisle, or an offer visible from it.",
                   "Tester une tête de gondole ou une promotion visible depuis l'allée.")))

    if a.session.actions_trusted:
        enough = z[z.stoppers >= MIN_SAMPLE]
        if len(enough) >= 2:
            hesitant, median_inter = _hesitant(a)
            for r in hesitant:
                out.append(Insight(
                    "opportunity", tr(f"{r.name}: people hesitate", f"{r.name} : les clients hésitent"),
                    tr(f"Median stop of {secs(r.median_stop)}, but only {pct(r.interaction_rate)} "
                       f"interact with a product (median: {pct(median_inter)}).",
                       f"Arrêt médian de {secs(r.median_stop)}, mais {pct(r.interaction_rate)} "
                       f"seulement interagissent avec un produit "
                       f"(médiane : {pct(median_inter)})."),
                    tr("Check that prices are easy to read, the shelf is well organised "
                       "and the products are in stock.",
                       "Vérifier la lisibilité des prix, l'organisation du rayon "
                       "et la disponibilité des produits.")))
            best = enough.sort_values("interaction_rate").iloc[-1]
            if best.interaction_rate > 1.15 * median_inter:
                out.append(Insight(
                    "strength", tr(f"{best['name']}: the most engaging shelf",
                                   f"{best['name']} : le rayon le plus engageant"),
                    tr(f"{pct(best.interaction_rate)} of those who stop interact "
                       f"with a product (median: {pct(median_inter)}).",
                       f"{pct(best.interaction_rate)} des clients arrêtés interagissent "
                       f"avec un produit (médiane : {pct(median_inter)})."),
                    tr("Use its layout as a model for weaker shelves.",
                       "S'inspirer de sa présentation pour les rayons moins performants.")))
        for r in z[z.takers >= MIN_SAMPLE].itertuples():
            if r.put_back / r.takers >= 0.3:
                out.append(Insight(
                    "alert", tr(f"{r.name}: products often put back",
                                f"{r.name} : produits souvent reposés"),
                    tr(f"{r.put_back} of {r.takers} people put a product back after taking it.",
                       f"{r.put_back} clients sur {r.takers} reposent un produit après l'avoir pris."),
                    tr("Compare prices and product information with the alternatives on the shelf.",
                       "Comparer les prix et l'information produit avec les alternatives du rayon.")))

    moves = a.transitions()
    if moves.to_numpy().max() >= MIN_SAMPLE:
        src, dst = moves.stack().idxmax()
        n, total = moves.loc[src, dst], moves.loc[src].sum()
        src, dst = a.zones[src].name, a.zones[dst].name
        out.append(Insight(
            "opportunity", tr(f"Common route: {src} → {dst}", f"Parcours fréquent : {src} → {dst}"),
            tr(f"{n} moves, or {pct(n / total)} of the people who go on after {src}.",
               f"{n} enchaînements, soit {pct(n / total)} des clients qui continuent après {src}."),
            tr(f"Place products that go together between {src} and {dst}.",
               f"Proposer des produits complémentaires entre {src} et {dst}.")))

    if a.session.duration >= 600:
        occ = a.occupancy(bins=max(4, int(a.session.duration // 300)))
        step = occ.t.iloc[1] - occ.t.iloc[0]
        peak, mean = occ.loc[occ.people.idxmax()], occ.people.mean()
        if peak.people >= 1.6 * mean:
            out.append(Insight(
                "alert", tr(f"Rush between {peak.t / 60:.0f} and {(peak.t + step) / 60:.0f} min",
                            f"Pic d'affluence entre {peak.t / 60:.0f} et {(peak.t + step) / 60:.0f} min"),
                tr(f"{decimal(peak.people)} people present on average in this period, "
                   f"against {decimal(mean)} overall.",
                   f"{decimal(peak.people)} personnes présentes en moyenne sur ce créneau, "
                   f"contre {decimal(mean)} sur toute la période."),
                tr("Plan more staff in the aisles and at the checkout at that time.",
                   "Prévoir plus de personnel en rayon et en caisse sur ce créneau.")))
    order = {"alert": 0, "opportunity": 1, "strength": 2}
    return sorted(out, key=lambda i: order[i.kind])
