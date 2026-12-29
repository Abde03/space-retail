"""Turn raw tracks into traffic, dwell, journey and conversion figures.

Vocabulary
  visit        one continuous presence of a track inside a zone
  stop         a visit lasting at least `stop_s` seconds
  interaction  a recognised action during a stop (reach, take, inspect or put back)
  staff        a track that spends at least STAFF_SHARE of its time in staff zones;
               left out of every figure
"""
from __future__ import annotations

import cv2
import numpy as np
import pandas as pd

from .session import CHECKOUT, SHELF, STAFF, Session, Zone

TAKE, RETURN, INSPECT = "take", "return", "inspect"
STAFF_SHARE = 0.5  # a customer leaning over the counter stays a customer
VISIT_COLUMNS = ["track_id", "zone_id", "t_start", "t_end", "dwell"]


def locate(tracks: pd.DataFrame, zones: list[Zone], width: int, height: int) -> pd.DataFrame:
    """Add the foot point (where the person stands) and its zone."""
    df = tracks.copy()
    df["x"] = (df.x1 + df.x2) / 2
    df["y"] = df.y2
    labels = np.zeros((height, width), np.uint8)
    for i, zone in enumerate(zones, start=1):
        cv2.fillPoly(labels, [zone.pixels(width, height)], i)
    xi = df.x.round().clip(0, width - 1).astype(int)
    yi = df.y.round().clip(0, height - 1).astype(int)
    ids = np.array([None] + [z.id for z in zones], dtype=object)
    df["zone_id"] = ids[labels[yi, xi]]
    return df


def drop_short_tracks(tracks: pd.DataFrame, min_s: float = 1.0) -> pd.DataFrame:
    """Remove flickering detections that never became a real trajectory."""
    span = tracks.groupby("track_id").t.agg(lambda t: t.max() - t.min())
    return tracks[tracks.track_id.isin(span[span >= min_s].index)]


def staff_tracks(located: pd.DataFrame, zones: list[Zone]) -> set[int]:
    """Tracks that mostly stand in a staff zone."""
    ids = [z.id for z in zones if z.kind == STAFF]
    share = located.zone_id.isin(ids).groupby(located.track_id).mean()
    return set(share[share >= STAFF_SHARE].index) if ids else set()


def zone_visits(located: pd.DataFrame, sample_dt: float,
                gap_s: float = 1.0, min_dwell: float = 0.5) -> pd.DataFrame:
    """Group samples into visits, bridging absences up to `gap_s`."""
    df = located[located.zone_id.notna()].sort_values(["track_id", "zone_id", "t"])
    if df.empty:
        return pd.DataFrame(columns=VISIT_COLUMNS)
    keys = ["track_id", "zone_id"]
    gap = df.groupby(keys).t.diff()
    visit = (gap.isna() | (gap > gap_s + sample_dt)).cumsum()
    out = df.groupby(keys + [visit.rename("visit")]).t.agg(["min", "max"]).reset_index()
    out = out.rename(columns={"min": "t_start", "max": "t_end"})
    out["t_end"] += sample_dt
    out["dwell"] = out.t_end - out.t_start
    out = out[out.dwell >= min_dwell]
    return out.sort_values(["track_id", "t_start"])[VISIT_COLUMNS].reset_index(drop=True)


class Analysis:
    """Every figure the dashboard shows, for one session and stop threshold."""

    def __init__(self, session: Session, stop_s: float = 3.0):
        self.session, self.stop_s = session, stop_s
        self.zones = {z.id: z for z in session.zones}
        self.shelves = [z for z in session.zones if z.kind == SHELF]
        self.checkouts = [z for z in session.zones if z.kind == CHECKOUT]
        tracks = drop_short_tracks(session.tracks)
        located = locate(tracks, session.zones, session.width, session.height)
        staff = staff_tracks(located, session.zones)
        self.n_staff = len(staff)
        self.located = located[~located.track_id.isin(staff)]
        self.visits = zone_visits(self.located, session.sample_dt)
        self.stops = self.visits[self.visits.dwell >= stop_s]
        self.interactions = self._interactions_during_stops()
        self.n_tracks = int(self.located.track_id.nunique())
        self.zone_stats = self._zone_stats()

    def _interactions_during_stops(self) -> pd.DataFrame:
        actions = self.session.actions
        if actions.empty or self.stops.empty:
            return actions.iloc[0:0]
        pairs = self.stops[["track_id", "zone_id"]].drop_duplicates()
        return actions.merge(pairs, on=["track_id", "zone_id"])

    def _zone_stats(self) -> pd.DataFrame:
        rows = []
        for z in self.shelves:
            v = self.visits[self.visits.zone_id == z.id]
            s = self.stops[self.stops.zone_id == z.id]
            a = self.interactions[self.interactions.zone_id == z.id]
            visitors, stoppers = v.track_id.nunique(), s.track_id.nunique()
            interacting = a.track_id.nunique()
            takers = set(a[a.action == TAKE].track_id)
            returners = set(a[a.action == RETURN].track_id)
            rows.append({
                "zone_id": z.id, "name": z.name,
                "visitors": visitors,
                "visit_share": visitors / self.n_tracks if self.n_tracks else 0.0,
                "stoppers": stoppers,
                "stop_rate": stoppers / visitors if visitors else 0.0,
                "median_stop": float(s.dwell.median()) if len(s) else 0.0,
                "total_dwell": float(v.dwell.sum()),
                "interacting": interacting,
                "interaction_rate": interacting / stoppers if stoppers else 0.0,
                "takers": len(takers),
                "put_back": len(takers & returners),
            })
        return pd.DataFrame(rows, columns=[
            "zone_id", "name", "visitors", "visit_share", "stoppers", "stop_rate",
            "median_stop", "total_dwell", "interacting", "interaction_rate",
            "takers", "put_back"])

    def outside_share(self) -> float:
        """Share of presence that falls in no zone (badly drawn zones, mostly)."""
        return float(self.located.zone_id.isna().mean()) if len(self.located) else 0.0

    def funnel(self) -> list[tuple[str, int]]:
        """Nested stages: each one counts a subset of the previous one."""
        shelf_ids = {z.id for z in self.shelves}
        stage = set(self.located.track_id)
        out = [("detected", len(stage))]
        stage = stage & set(self.visits[self.visits.zone_id.isin(shelf_ids)].track_id)
        out.append(("visited", len(stage)))
        stage = stage & set(self.stops[self.stops.zone_id.isin(shelf_ids)].track_id)
        out.append(("stopped", len(stage)))
        if self.session.actions_trusted:  # missed actions would zero every later stage
            act = self.interactions[self.interactions.zone_id.isin(shelf_ids)]
            stage = stage & set(act.track_id)
            out.append(("interacted", len(stage)))
        if self.checkouts:
            ids = {z.id for z in self.checkouts}
            stage = stage & set(self.visits[self.visits.zone_id.isin(ids)].track_id)
            out.append(("checkout", len(stage)))
        return out

    def journeys(self) -> pd.Series:
        """Ordered shelf stops per track, immediate repeats collapsed."""
        ids = {z.id for z in self.shelves}
        s = self.stops[self.stops.zone_id.isin(ids)].sort_values(["track_id", "t_start"])
        s = s[(s.zone_id != s.zone_id.shift()) | (s.track_id != s.track_id.shift())]
        return s.groupby("track_id").zone_id.agg(tuple)

    def transitions(self) -> pd.DataFrame:
        """Shelf-to-shelf counts: rows are origins, columns destinations."""
        ids = [z.id for z in self.shelves]
        m = pd.DataFrame(0, index=ids, columns=ids)
        for path in self.journeys():
            for a, b in zip(path, path[1:]):
                m.loc[a, b] += 1
        return m

    def occupancy(self, bins: int = 60) -> pd.DataFrame:
        """Average number of people present in each time slice."""
        s = self.session
        width = max(s.duration / bins, s.sample_dt)
        n = max(1, int(np.ceil(s.duration / width)))
        idx = np.minimum((self.located.t / width).astype(int), n - 1)
        samples = np.bincount(idx, minlength=n)
        # The last slice can be shorter than the others.
        lengths = np.minimum((np.arange(n) + 1) * width, s.duration) - np.arange(n) * width
        return pd.DataFrame({"t": np.arange(n) * width,
                             "people": samples * s.sample_dt / np.maximum(lengths, s.sample_dt)})

    def heatmap(self, cols: int = 160) -> np.ndarray:
        """Smoothed time spent per floor cell, scaled so the maximum is 1."""
        s = self.session
        rows = max(1, round(cols * s.height / s.width))
        grid = np.zeros((rows, cols), np.float32)
        xi = (self.located.x / s.width * cols).astype(int).clip(0, cols - 1)
        yi = (self.located.y / s.height * rows).astype(int).clip(0, rows - 1)
        np.add.at(grid, (yi, xi), s.sample_dt)
        grid = cv2.GaussianBlur(grid, (0, 0), cols * 0.018)
        return grid / grid.max() if grid.max() > 0 else grid
