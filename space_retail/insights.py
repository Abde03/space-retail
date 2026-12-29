"""Shelf profiles and recommendations from explicit rules, each with its figures."""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

from .analytics import Analysis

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


def pct(x: float) -> str:
    return f"{x * 100:.0f} %"


def secs(x: float) -> str:
    return f"{x:.0f} s" if x < 90 else f"{x / 60:.1f} min".replace(".", ",")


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
    ("high", "high"): "Rayon moteur",
    ("high", "average"): "Très fréquenté",
    ("high", "low"): "Beaucoup de passage, peu d'arrêts",
    ("average", "high"): "Retient les clients",
    ("average", "average"): "Dans la moyenne",
    ("average", "low"): "On passe sans s'arrêter",
    ("low", "high"): "Peu visité, mais retient",
    ("low", "average"): "Peu visité",
    ("low", "low"): "Peu visité, peu d'arrêts",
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
        evidence = f"{pct(r.visit_share)} des clients y passent"
        if r.visitors < MIN_SAMPLE:
            label = {"low": "Peu visité"}.get(traffic, "Trop peu de visiteurs")
            evidence += f" ({r.visitors}) : trop peu pour juger les arrêts."
        elif r.zone_id in hesitant:
            label = "On s'arrête, on hésite"
            evidence += (f". Arrêt médian de {secs(r.median_stop)}, mais {pct(r.interaction_rate)} "
                         "des clients arrêtés interagissent avec un produit.")
        else:
            label = PROFILES[traffic, level(r.stoppers, r.visitors, stop_rate)]
            evidence += f", {pct(r.stop_rate)} d'entre eux s'arrêtent."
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
            "alert", f"{cold['name']} : zone froide",
            f"{pct(cold.visit_share)} des trajectoires y passent ({cold.visitors:.0f}), "
            f"contre {median_visitors:.0f} pour le rayon médian.",
            "Améliorer la signalétique vers ce rayon, ou y placer un produit d'appel."))

    for r in busy.itertuples():
        if (r.visitors >= median_visitors and r.stop_rate < 0.7 * median_stop_rate
                and level(r.stoppers, r.visitors, median_stop_rate) == "low"):
            out.append(Insight(
                "opportunity", f"{r.name} : beaucoup de passage, peu d'arrêts",
                f"{r.visitors} visiteurs, mais {pct(r.stop_rate)} s'arrêtent "
                f"(médiane des rayons : {pct(median_stop_rate)}).",
                "Tester une tête de gondole ou une promotion visible depuis l'allée."))

    if a.session.actions_trusted:
        enough = z[z.stoppers >= MIN_SAMPLE]
        if len(enough) >= 2:
            hesitant, median_inter = _hesitant(a)
            for r in hesitant:
                out.append(Insight(
                    "opportunity", f"{r.name} : les clients hésitent",
                    f"Arrêt médian de {secs(r.median_stop)}, mais {pct(r.interaction_rate)} "
                    f"seulement interagissent avec un produit "
                    f"(médiane : {pct(median_inter)}).",
                    "Vérifier la lisibilité des prix, l'organisation du rayon "
                    "et la disponibilité des produits."))
            best = enough.sort_values("interaction_rate").iloc[-1]
            if best.interaction_rate > 1.15 * median_inter:
                out.append(Insight(
                    "strength", f"{best['name']} : le rayon le plus engageant",
                    f"{pct(best.interaction_rate)} des clients arrêtés interagissent "
                    f"avec un produit (médiane : {pct(median_inter)}).",
                    "S'inspirer de sa présentation pour les rayons moins performants."))
        for r in z[z.takers >= MIN_SAMPLE].itertuples():
            if r.put_back / r.takers >= 0.3:
                out.append(Insight(
                    "alert", f"{r.name} : produits souvent reposés",
                    f"{r.put_back} clients sur {r.takers} reposent un produit après l'avoir pris.",
                    "Comparer les prix et l'information produit avec les alternatives du rayon."))

    moves = a.transitions()
    if moves.to_numpy().max() >= MIN_SAMPLE:
        src, dst = moves.stack().idxmax()
        n, total = moves.loc[src, dst], moves.loc[src].sum()
        src, dst = a.zones[src].name, a.zones[dst].name
        out.append(Insight(
            "opportunity", f"Parcours fréquent : {src} → {dst}",
            f"{n} enchaînements, soit {pct(n / total)} des clients qui continuent après {src}.",
            f"Proposer des produits complémentaires entre {src} et {dst}."))

    if a.session.duration >= 600:
        occ = a.occupancy(bins=max(4, int(a.session.duration // 300)))
        step = occ.t.iloc[1] - occ.t.iloc[0]
        peak, mean = occ.loc[occ.people.idxmax()], occ.people.mean()
        if peak.people >= 1.6 * mean:
            out.append(Insight(
                "alert", f"Pic d'affluence entre {peak.t / 60:.0f} et {(peak.t + step) / 60:.0f} min",
                f"{peak.people:.1f} personnes présentes en moyenne sur ce créneau, "
                f"contre {mean:.1f} sur toute la période.".replace(".", ",", 2),
                "Prévoir plus de personnel en rayon et en caisse sur ce créneau."))
    order = {"alert": 0, "opportunity": 1, "strength": 2}
    return sorted(out, key=lambda i: order[i.kind])
