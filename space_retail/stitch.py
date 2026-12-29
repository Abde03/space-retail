"""Rejoin tracks that were split when people hid one another.

A person who reappears gets a new number, so visitors are over-counted. Two pieces
are joined when the second starts soon after the first ends, close to it, and the
clothes have the same colours. The longer the absence, the closer the match must be.
"""
from __future__ import annotations

import cv2
import numpy as np
import pandas as pd

MAX_GAP_S = 30.0
MAX_OVERLAP_S = 0.5  # both numbers can coexist for a few frames
MIN_SIMILARITY = 0.75  # two people in dark clothes can still exceed this
SHORT_GAP_S = 5.0  # beyond this absence, colours must match better...
LONG_GAP_EXTRA = 0.1  # ...by up to this much at the longest absence
FAR_EXTRA = 0.05  # and by this much for each body height beyond the first
MAX_REACH = 5.0  # body heights
ROUNDS = 5  # a joined person has better-known colours, which can reveal more joins
BINS = (12, 4, 4)


def similarities(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Bhattacharyya coefficients: 1 for identical colours, 0 for none shared."""
    share = lambda x: np.sqrt(x / np.maximum(x.sum(axis=1, keepdims=True), 1e-9))
    return share(a) @ share(b).T


class Appearance:
    """Average clothing colour of each track."""

    def __init__(self):
        self.total: dict[int, np.ndarray] = {}

    @staticmethod
    def look(image: np.ndarray, boxes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Torso colours of each box, and whether someone stands in front of that torso."""
        colours = np.zeros((len(boxes), int(np.prod(BINS))))
        hidden = np.zeros(len(boxes), bool)
        for i, (x1, y1, x2, y2) in enumerate(boxes):
            w, h = x2 - x1, y2 - y1
            torso = image[int(max(0, y1 + .22 * h)):int(y1 + .55 * h),
                          int(max(0, x1 + .25 * w)):int(x2 - .25 * w)]
            if torso.size:
                hist = cv2.calcHist([cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)], [0, 1, 2], None,
                                    list(BINS), [0, 180, 0, 256, 0, 256]).ravel()
                colours[i] = hist / hist.sum()
            cx, cy = (x1 + x2) / 2, y1 + .4 * h
            hidden[i] = any(o[0] < cx < o[2] and o[1] < cy < o[3] and o[3] > y2
                            for j, o in enumerate(boxes) if j != i)
        return colours, hidden

    def add(self, track_id: int, colours: np.ndarray, hidden: bool = False) -> None:
        self.total[track_id] = (self.total.get(track_id, 0)
                                + colours * (0.05 if hidden else 1.0))


def _candidates(tracks: pd.DataFrame, total: dict[int, np.ndarray]) -> list[tuple]:
    """Pairs (margin above the required similarity, earlier, later), best first."""
    ends = {}
    for tid, g in tracks.sort_values("t").groupby("track_id"):
        # Heads stay visible above shelves and other people; feet often do not.
        first, last = g.iloc[0], g.iloc[-1]
        ends[tid] = (first.t, last.t, ((first.x1 + first.x2) / 2, first.y1),
                     ((last.x1 + last.x2) / 2, last.y1), float((g.y2 - g.y1).median()))
    ids = [t for t in ends if t in total]
    if not ids:
        return []
    colours = np.array([total[t] for t in ids])
    alike = similarities(colours, colours)
    out = []
    for i, a in enumerate(ids):
        _, a_end, _, a_pos, a_h = ends[a]
        for j, b in enumerate(ids):
            b_start, b_end, b_pos, _, b_h = ends[b]
            gap = b_start - a_end
            if a == b or b_end <= a_end or not -MAX_OVERLAP_S <= gap <= MAX_GAP_S:
                continue
            away = np.hypot(a_pos[0] - b_pos[0], a_pos[1] - b_pos[1]) / max(a_h, b_h)
            if away > min(MAX_REACH, 0.75 + 0.75 * max(gap, 0)):
                continue
            needed = (MIN_SIMILARITY + FAR_EXTRA * max(0, away - 1)
                      + LONG_GAP_EXTRA * max(0, gap - SHORT_GAP_S) / (MAX_GAP_S - SHORT_GAP_S))
            if alike[i, j] >= needed:
                out.append((alike[i, j] - needed, a, b))
    return sorted(out, reverse=True)


def stitch(tracks: pd.DataFrame, look: Appearance) -> pd.DataFrame:
    """Give the pieces of one person the number of the first piece."""
    out, total = tracks.copy(), dict(look.total)
    for _ in range(ROUNDS):
        after, before = {}, {}
        for _, a, b in _candidates(out, total):
            if a not in after and b not in before:
                after[a], before[b] = b, a
        if not before:
            break

        def first(tid):
            while tid in before:
                tid = before[tid]
            return tid
        joined = {}
        for tid, colours in total.items():
            joined[first(tid)] = joined.get(first(tid), 0) + colours
        total = joined
        out["track_id"] = out.track_id.map(first)
        # During a short overlap both pieces exist in one frame: keep the surer box.
        out = out.sort_values("conf", ascending=False).drop_duplicates(["frame", "track_id"])
    return out.sort_values(["frame", "track_id"]).reset_index(drop=True)
