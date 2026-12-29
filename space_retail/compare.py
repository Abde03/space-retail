"""Before and after: did a change in the store really change what people do?

Two shares never match exactly, even when nothing changed. Each difference comes with the
interval it could plausibly lie in (Agresti-Caffo), and is only called a change when that
interval leaves out zero. The 95 % confidence covers all the shelves of a comparison together
(Bonferroni): ten shelves must not mean ten chances of a false alarm.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from statistics import NormalDist

import cv2
import numpy as np

from .analytics import Analysis
from .insights import MIN_SAMPLE
from .session import Zone

CONFIDENCE = 0.95
SAME_ZONE = 0.7  # below this overlap, two outlines do not count the same floor
VISITS, STOPS = "visits", "stops"
UP, DOWN, UNCLEAR, FEW = "up", "down", "unclear", "few"


@dataclass
class Change:
    name: str    # shelf
    metric: str  # VISITS: share of everyone who goes there. STOPS: share of its visitors who stop
    before: tuple[int, int]  # people, out of how many
    after: tuple[int, int]
    low: float   # plausible range of the difference, as shares: 0.1 is 10 points
    high: float
    verdict: str

    @property
    def shares(self) -> tuple[float, float]:
        return tuple(k / n if n else 0.0 for k, n in (self.before, self.after))

    @property
    def difference(self) -> float:
        return self.shares[1] - self.shares[0]


def interval(before: tuple[int, int], after: tuple[int, int], z: float) -> tuple[float, float]:
    """Plausible range of the difference between two shares."""
    (p, n), (q, m) = (((k + 1) / (n + 2), n + 2) for k, n in (before, after))
    margin = z * sqrt(p * (1 - p) / n + q * (1 - q) / m)
    return max(-1.0, q - p - margin), min(1.0, q - p + margin)


def _key(zone: Zone) -> str:
    return zone.name.strip().casefold()


def pairs(before: Analysis, after: Analysis) -> list[tuple[Zone, Zone]]:
    """Shelves with the same name in both analyses, in the order of the first."""
    other = {_key(z): z for z in after.shelves}
    return [(z, other[_key(z)]) for z in before.shelves if _key(z) in other]


def unmatched(before: Analysis, after: Analysis) -> list[str]:
    a, b = ({_key(z): z.name for z in x.shelves} for x in (before, after))
    return [name for key, name in {**a, **b}.items() if (key in a) != (key in b)]


def compare(before: Analysis, after: Analysis) -> list[Change]:
    """Two rows per shelf: who goes there, and who stops once there."""
    rows = []
    for old, new in pairs(before, after):
        p, q = (a.zone_stats.set_index("zone_id").loc[z.id] for a, z in ((before, old), (after, new)))
        rows.append((new.name, VISITS, (int(p.visitors), before.n_tracks),
                     (int(q.visitors), after.n_tracks)))
        rows.append((new.name, STOPS, (int(p.stoppers), int(p.visitors)),
                     (int(q.stoppers), int(q.visitors))))
    judged = sum(min(b[1], a[1]) >= MIN_SAMPLE for *_, b, a in rows)
    z = NormalDist().inv_cdf(1 - (1 - CONFIDENCE) / 2 / max(judged, 1))
    out = []
    for name, metric, b, a in rows:
        low, high = interval(b, a, z)
        verdict = (FEW if min(b[1], a[1]) < MIN_SAMPLE else
                   UP if low > 0 else DOWN if high < 0 else UNCLEAR)
        out.append(Change(name, metric, b, a, low, high, verdict))
    return out


def moved_zones(before: Analysis, after: Analysis) -> list[str]:
    """Shelves whose outline differs so much that the counts are not of the same floor."""
    def mask(zone: Zone) -> np.ndarray:
        return cv2.fillPoly(np.zeros((300, 300), np.uint8), [zone.pixels(300, 300)], 1) > 0
    out = []
    for old, new in pairs(before, after):
        a, b = mask(old), mask(new)
        if (a & b).sum() < SAME_ZONE * (a | b).sum():
            out.append(new.name)
    return out
