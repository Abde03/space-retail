"""ByteTrack that also compares clothing colours.

ByteTrack matches people by position only, so two people who cross can swap numbers.
Here a match costs more when the colours differ and is refused when they clash.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from ultralytics.engine.results import Boxes
from ultralytics.trackers.basetrack import TrackState
from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.trackers.utils import matching

from .stitch import Appearance, similarities

MIN_CONFIDENCE = 0.1  # weak detections only extend a track, they never start one
COLOUR_WEIGHT = 0.75
USUAL_SIMILARITY = 0.8  # neutral: neither helps nor hurts a match
CLASH = 0.5  # below this similarity, never the same person
GROW = 0.2  # boxes are widened: at 8 fps a walker can leave their previous box
MEMORY = 0.97  # colours fade slowly, so a turn or a shadow is absorbed
REFUSED = 9.0

SETTINGS = dict(tracker_type="bytetrack", track_high_thresh=0.25, new_track_thresh=0.4,
                track_low_thresh=MIN_CONFIDENCE, track_buffer=30, match_thresh=0.9,
                fuse_score=False)
SECOND_THRESH = 0.5


def overlap(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Intersection over union of each box in `a` with each in `b`, after widening."""
    def grow(x):
        margin = (x[:, 2:] - x[:, :2]) * GROW
        return np.concatenate([x[:, :2] - margin, x[:, 2:] + margin], axis=1)
    a, b = grow(a), grow(b)
    size = np.clip(np.minimum(a[:, None, 2:], b[None, :, 2:])
                   - np.maximum(a[:, None, :2], b[None, :, :2]), 0, None)
    common = size.prod(axis=2)
    area = lambda x: (x[:, 2:] - x[:, :2]).prod(axis=1)
    return common / (area(a)[:, None] + area(b)[None] - common + 1e-9)


class ColourTracker(BYTETracker):
    def __init__(self):
        super().__init__(SimpleNamespace(**SETTINGS))
        self.appearance = Appearance()  # whole-track colours, used later to rejoin pieces
        self.recent: dict[int, np.ndarray] = {}

    def track(self, image: np.ndarray, detections: np.ndarray) -> list[tuple]:
        """detections: rows of x1, y1, x2, y2, confidence, class.
        Returns (track_id, x1, y1, x2, y2, confidence) for each person."""
        self.colours, self.hidden = Appearance.look(image, detections[:, :4])
        people = []
        for x1, y1, x2, y2, tid, conf, _, i in self.update(Boxes(detections, image.shape[:2])):
            tid, i = int(tid), int(i)
            self.appearance.add(tid, self.colours[i], self.hidden[i])
            weight = 0.05 if self.hidden[i] else 1.0
            self.recent[tid] = self.recent.get(tid, 0) * MEMORY + weight * self.colours[i]
            people.append((tid, float(x1), float(y1), float(x2), float(y2), float(conf)))
        return people

    def get_dists(self, tracks, detections) -> np.ndarray:
        if not tracks or not detections:
            return np.zeros((len(tracks), len(detections)), np.float32)
        apart = 1 - overlap(np.array([t.xyxy for t in tracks], float),
                            np.array([d.xyxy for d in detections], float))
        rows = [int(d.idx) for d in detections]
        seen = np.array([self.recent.get(t.track_id, np.zeros(self.colours.shape[1]))
                         for t in tracks])
        alike = similarities(seen, self.colours[rows])
        # A torso behind someone else shows that other person's clothes: ignore it.
        known = (seen.sum(axis=1) > 0.5)[:, None] & ~self.hidden[rows][None]
        cost = apart + COLOUR_WEIGHT * np.where(known, USUAL_SIMILARITY - alike, 0)
        cost[(apart >= 0.999) | (known & (alike < CLASH))] = REFUSED
        return cost.astype(np.float32)

    def _second_association(self, pool, unmatched, detections, activated, refound, lost):
        """Weak detections: same rule as strong ones, with a stricter limit."""
        tracks = [pool[i] for i in unmatched if pool[i].state == TrackState.Tracked]
        left = list(range(len(tracks)))
        if tracks and detections:
            pairs, left, _ = matching.linear_assignment(self.get_dists(tracks, detections),
                                                        thresh=SECOND_THRESH)
            self._apply_matches(pairs, tracks, detections, activated, refound)
        self._handle_unmatched(tracks, left, activated, lost)

    def _init_new_tracks(self, unmatched, detections, activated, refound=None):
        """ByteTrack drops a new track that sits on a lost one, as a duplicate. Here the
        colours already refused that match: it is someone else, so forget the lost one
        (stitching can still rejoin it if that person comes back)."""
        new = [detections[i] for i in unmatched]
        if new and self.lost_stracks:
            on_top = matching.iou_distance(self.lost_stracks, new).min(axis=1) < 0.15
            self.lost_stracks = [t for t, gone in zip(self.lost_stracks, on_top) if not gone]
        super()._init_new_tracks(unmatched, detections, activated, refound)
